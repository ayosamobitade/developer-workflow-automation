from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_compliance_record import (
    PaymentProviderComplianceRecord,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_compliance_record_selector import (
    count_payment_provider_compliance_records,
    filter_payment_provider_compliance_records,
    get_all_payment_provider_compliance_records,
    get_payment_provider_compliance_record,
    get_payment_provider_compliance_record_queryset,
    get_payment_provider_compliance_record_statistics,
    get_payment_provider_compliance_records,
    get_payment_provider_compliance_records_for_authority_type,
    get_payment_provider_compliance_records_for_certificate_number,
    get_payment_provider_compliance_records_for_external_id,
    get_payment_provider_compliance_records_for_jurisdiction,
    get_payment_provider_compliance_records_for_owner,
    get_payment_provider_compliance_records_for_owner_id,
    get_payment_provider_compliance_records_for_provider,
    get_payment_provider_compliance_records_for_provider_id,
    get_payment_provider_compliance_records_for_record_type,
    get_payment_provider_compliance_records_for_reference_number,
    get_payment_provider_compliance_records_for_severity,
    get_payment_provider_compliance_records_for_status,
    get_payment_provider_compliance_records_for_verification_status,
    get_payment_provider_compliance_records_for_verifier,
    get_payment_provider_compliance_records_for_verifier_id,
    list_payment_provider_compliant_records,
    list_payment_provider_compliance_records_for_export,
    list_payment_provider_compliance_reviews_due,
    list_payment_provider_compliance_reviews_overdue,
    list_payment_provider_critical_compliance_records,
    list_payment_provider_expired_compliance_records,
    list_payment_provider_expiring_compliance_records,
    list_payment_provider_failed_verification_records,
    list_payment_provider_high_risk_compliance_records,
    list_payment_provider_non_compliant_records,
    list_payment_provider_pending_compliance_records,
    list_payment_provider_remediation_records,
    list_payment_provider_unverified_compliance_records,
    list_recent_payment_provider_compliance_records,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


@pytest.fixture
def payment_provider(db):
    return PaymentProviderFactory()


@pytest.fixture
def another_payment_provider(db):
    return PaymentProviderFactory()


@pytest.fixture
def compliance_record_factory(db):
    def create(payment_provider, **overrides):
        defaults = {
            "record_type": PaymentProviderComplianceRecord.RecordType.REGULATORY_REQUIREMENT,
            "status": PaymentProviderComplianceRecord.Status.PENDING,
            "severity": PaymentProviderComplianceRecord.Severity.INFO,
            "title": "Compliance requirement",
            "authority_type": PaymentProviderComplianceRecord.AuthorityType.REGULATOR,
            "verification_status": PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED,
        }
        defaults.update(overrides)
        return PaymentProviderComplianceRecord.objects.create(
            payment_provider=payment_provider,
            **defaults,
        )

    return create


@pytest.fixture
def compliance_records(
    payment_provider,
    another_payment_provider,
    compliance_record_factory,
):
    now = timezone.now()

    return {
        "compliant": compliance_record_factory(
            payment_provider,
            record_type=PaymentProviderComplianceRecord.RecordType.CERTIFICATION,
            status=PaymentProviderComplianceRecord.Status.COMPLIANT,
            severity=PaymentProviderComplianceRecord.Severity.LOW,
            title="PCI certification",
            requirement_code="PCI-DSS-01",
            requirement_name="PCI DSS compliance",
            authority_name="Payment Card Industry",
            jurisdiction="NG",
            reference_number="REF-PCI-001",
            certificate_number="CERT-PCI-001",
            issued_at=now - timedelta(days=60),
            effective_at=now - timedelta(days=59),
            expires_at=now + timedelta(days=60),
            next_review_at=now + timedelta(days=15),
            verification_status=PaymentProviderComplianceRecord.VerificationStatus.VERIFIED,
            verified_at=now - timedelta(days=30),
            source="regulatory_import",
            external_id="EXT-COMP-001",
            description="PCI compliance certification",
            notes="Annual certification",
        ),
        "non_compliant": compliance_record_factory(
            payment_provider,
            record_type=PaymentProviderComplianceRecord.RecordType.SECURITY,
            status=PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
            severity=PaymentProviderComplianceRecord.Severity.CRITICAL,
            title="Security control failure",
            requirement_code="SEC-001",
            authority_type=PaymentProviderComplianceRecord.AuthorityType.GOVERNMENT,
            jurisdiction="GH",
            expires_at=now - timedelta(days=5),
            next_review_at=now - timedelta(days=3),
            verification_status=PaymentProviderComplianceRecord.VerificationStatus.FAILED,
            external_id="EXT-COMP-002",
        ),
        "partially_compliant": compliance_record_factory(
            payment_provider,
            record_type=PaymentProviderComplianceRecord.RecordType.AML,
            status=PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
            severity=PaymentProviderComplianceRecord.Severity.HIGH,
            title="AML remediation required",
            requirement_code="AML-002",
            jurisdiction="NG",
            expires_at=now + timedelta(days=10),
            next_review_at=now - timedelta(days=1),
            verification_status=PaymentProviderComplianceRecord.VerificationStatus.PENDING,
            external_id="EXT-COMP-003",
        ),
        "remediation": compliance_record_factory(
            payment_provider,
            record_type=PaymentProviderComplianceRecord.RecordType.DATA_PROTECTION,
            status=PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
            severity=PaymentProviderComplianceRecord.Severity.MEDIUM,
            title="Data protection remediation",
            next_review_at=now - timedelta(days=2),
            verification_status=PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED,
        ),
        "pending": compliance_record_factory(
            payment_provider,
            record_type=PaymentProviderComplianceRecord.RecordType.POLICY,
            status=PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
            severity=PaymentProviderComplianceRecord.Severity.INFO,
            title="Internal policy review",
            verification_status=PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED,
        ),
        "other_provider": compliance_record_factory(
            another_payment_provider,
            record_type=PaymentProviderComplianceRecord.RecordType.LICENSE,
            status=PaymentProviderComplianceRecord.Status.COMPLIANT,
            severity=PaymentProviderComplianceRecord.Severity.CRITICAL,
            title="Other provider license",
            jurisdiction="US",
        ),
    }


@pytest.mark.django_db
class TestPaymentProviderComplianceRecordQueryset:
    def test_base_queryset_returns_queryset(self, compliance_records):
        queryset = get_payment_provider_compliance_record_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentProviderComplianceRecord
        assert queryset.count() == len(compliance_records)

    def test_base_queryset_selects_related_relationships(self):
        queryset = get_payment_provider_compliance_record_queryset()

        assert {"payment_provider", "owner", "verified_by"}.issubset(
            set(queryset.query.select_related)
        )

    def test_base_queryset_orders_newest_first(self, compliance_records):
        records = list(get_payment_provider_compliance_record_queryset())

        expected = sorted(
            records,
            key=lambda record: (record.created_at, str(record.id)),
            reverse=True,
        )

        assert records == expected

    def test_get_all_returns_optimized_queryset(self, compliance_records):
        queryset = get_all_payment_provider_compliance_records()

        assert isinstance(queryset, QuerySet)
        assert queryset.count() == len(compliance_records)
        assert {"payment_provider", "owner", "verified_by"}.issubset(
            set(queryset.query.select_related)
        )


@pytest.mark.django_db
class TestFilterPaymentProviderComplianceRecords:
    def test_returns_all_records_without_filters(self, compliance_records):
        queryset = filter_payment_provider_compliance_records()

        assert queryset.count() == len(compliance_records)

    def test_accepts_custom_queryset_and_preserves_its_restrictions(
        self,
        payment_provider,
        another_payment_provider,
        compliance_records,
    ):
        base_queryset = PaymentProviderComplianceRecord.objects.filter(
            payment_provider=payment_provider
        )

        queryset = filter_payment_provider_compliance_records(
            queryset=base_queryset,
            status=PaymentProviderComplianceRecord.Status.COMPLIANT,
        )

        assert queryset.count() == 1
        assert queryset.get().title == "PCI certification"

    def test_filters_by_provider(self, payment_provider, compliance_records):
        queryset = filter_payment_provider_compliance_records(
            payment_provider=payment_provider
        )

        assert queryset.count() == 5
        assert all(
            record.payment_provider_id == payment_provider.pk
            for record in queryset
        )

    def test_filters_by_provider_id(self, payment_provider, compliance_records):
        queryset = filter_payment_provider_compliance_records(
            payment_provider_id=payment_provider.pk
        )

        assert queryset.count() == 5

    def test_filters_by_owner_and_verifier_ids_without_related_user(
        self,
        compliance_records,
    ):
        assert filter_payment_provider_compliance_records(owner_id=None).count() == 6
        assert filter_payment_provider_compliance_records(
            verified_by_id=None
        ).count() == 6

    @pytest.mark.parametrize(
        ("field", "value", "expected_title"),
        [
            ("record_type", " certification ", "PCI certification"),
            ("status", " compliant ", "PCI certification"),
            ("severity", " low ", "PCI certification"),
            ("authority_type", " regulator ", "PCI certification"),
            ("verification_status", " verified ", "PCI certification"),
        ],
    )
    def test_choice_filters_normalize_case_and_whitespace(
        self,
        compliance_records,
        field,
        value,
        expected_title,
    ):
        queryset = filter_payment_provider_compliance_records(**{field: value})

        assert queryset.count() == 1
        assert queryset.get().title == expected_title

    @pytest.mark.parametrize(
        ("field", "values", "expected_count"),
        [
            ("record_type", ["CERTIFICATION", "SECURITY"], 2),
            ("status", ("COMPLIANT", "NON_COMPLIANT"), 3),
            ("severity", {"HIGH", "CRITICAL"}, 3),
            ("authority_type", ["REGULATOR", "GOVERNMENT"], 2),
            ("verification_status", ["FAILED", "PENDING"], 2),
        ],
    )
    def test_choice_filters_accept_iterables(
        self,
        compliance_records,
        field,
        values,
        expected_count,
    ):
        assert filter_payment_provider_compliance_records(
            **{field: values}
        ).count() == expected_count

    @pytest.mark.parametrize(
        ("field", "value", "expected_title"),
        [
            ("requirement_code", " pci-dss-01 ", "PCI certification"),
            ("requirement_name", " PCI DSS COMPLIANCE ", "PCI certification"),
            ("authority_name", " payment card industry ", "PCI certification"),
            ("reference_number", " ref-pci-001 ", "PCI certification"),
            ("certificate_number", " cert-pci-001 ", "PCI certification"),
        ],
    )
    def test_text_identifier_filters_are_case_insensitive(
        self,
        compliance_records,
        field,
        value,
        expected_title,
    ):
        queryset = filter_payment_provider_compliance_records(**{field: value})

        assert queryset.count() == 1
        assert queryset.get().title == expected_title

    @pytest.mark.parametrize(
        ("field", "value", "expected_title"),
        [
            ("jurisdiction", "ng", "PCI certification"),
            ("source", "regulatory_import", "PCI certification"),
            ("external_id", "EXT-COMP-001", "PCI certification"),
        ],
    )
    def test_exact_filters(
        self,
        compliance_records,
        field,
        value,
        expected_title,
    ):
        queryset = filter_payment_provider_compliance_records(**{field: value})

        assert queryset.count() == 1
        assert queryset.get().title == expected_title

    @pytest.mark.parametrize(
        ("filter_name", "expected_title"),
        [
            ("issued_after", "PCI certification"),
            ("issued_before", "PCI certification"),
            ("effective_after", "PCI certification"),
            ("effective_before", "PCI certification"),
            ("expires_after", "PCI certification"),
            ("expires_before", "PCI certification"),
            ("reviewed_after", None),
            ("reviewed_before", None),
            ("next_review_after", "PCI certification"),
            ("next_review_before", "AML remediation required"),
            ("created_after", None),
            ("created_before", None),
            ("updated_after", None),
            ("updated_before", None),
        ],
    )
    def test_date_filters(
        self,
        compliance_records,
        filter_name,
        expected_title,
    ):
        now = timezone.now()
        values = {
            "issued_after": now - timedelta(days=90),
            "issued_before": now,
            "effective_after": now - timedelta(days=90),
            "effective_before": now,
            "expires_after": now - timedelta(days=10),
            "expires_before": now + timedelta(days=90),
            "reviewed_after": now - timedelta(days=1),
            "reviewed_before": now + timedelta(days=1),
            "next_review_after": now,
            "next_review_before": now,
            "created_after": now - timedelta(days=1),
            "created_before": now + timedelta(days=1),
            "updated_after": now - timedelta(days=1),
            "updated_before": now + timedelta(days=1),
        }

        queryset = filter_payment_provider_compliance_records(
            **{filter_name: values[filter_name]}
        )

        if expected_title is None:
            assert queryset.count() == 0
        else:
            assert expected_title in queryset.values_list("title", flat=True)

    @pytest.mark.parametrize(
        ("filter_name", "expected_titles"),
        [
            ("has_owner", []),
            ("has_verifier", []),
            ("has_expiry", [
                "PCI certification",
                "Security control failure",
                "AML remediation required",
            ]),
            ("has_certificate", ["PCI certification"]),
        ],
    )
    def test_boolean_presence_filters(
        self,
        compliance_records,
        filter_name,
        expected_titles,
    ):
        queryset = filter_payment_provider_compliance_records(
            **{filter_name: True}
        )

        assert set(queryset.values_list("title", flat=True)) == set(expected_titles)

    @pytest.mark.parametrize(
        ("filter_name", "expected_count"),
        [
            ("has_owner", 6),
            ("has_verifier", 6),
            ("has_expiry", 3),
            ("has_certificate", 5),
        ],
    )
    def test_negative_boolean_presence_filters(
        self,
        compliance_records,
        filter_name,
        expected_count,
    ):
        queryset = filter_payment_provider_compliance_records(
            **{filter_name: False}
        )

        assert queryset.count() == expected_count

    def test_is_expired_true(self, compliance_records):
        queryset = filter_payment_provider_compliance_records(is_expired=True)

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure"
        }

    def test_is_expired_false_includes_unexpired_and_without_expiry(
        self,
        compliance_records,
    ):
        queryset = filter_payment_provider_compliance_records(is_expired=False)

        assert queryset.count() == 5
        assert "Security control failure" not in queryset.values_list(
            "title", flat=True
        )

    def test_expiring_before_filters_to_currently_expiring_records(
        self,
        compliance_records,
    ):
        queryset = filter_payment_provider_compliance_records(
            expiring_before=timezone.now() + timedelta(days=20)
        )

        assert set(queryset.values_list("title", flat=True)) == {
            "AML remediation required"
        }

    def test_expiring_after_filters_by_lower_expiry_bound(
        self,
        compliance_records,
    ):
        queryset = filter_payment_provider_compliance_records(
            expiring_after=timezone.now() + timedelta(days=5)
        )

        assert set(queryset.values_list("title", flat=True)) == {
            "PCI certification",
            "AML remediation required",
        }

    def test_review_due_true(self, compliance_records):
        queryset = filter_payment_provider_compliance_records(review_due=True)

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "AML remediation required",
            "Data protection remediation",
        }

    def test_review_due_false(self, compliance_records):
        queryset = filter_payment_provider_compliance_records(review_due=False)

        assert "Security control failure" not in queryset.values_list(
            "title", flat=True
        )
        assert "AML remediation required" not in queryset.values_list(
            "title", flat=True
        )

    def test_review_overdue_true_only_includes_actionable_overdue_records(
        self,
        compliance_records,
    ):
        queryset = filter_payment_provider_compliance_records(
            review_overdue=True
        )

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "AML remediation required",
            "Data protection remediation",
        }

    def test_review_overdue_false_excludes_actionable_overdue_records(
        self,
        compliance_records,
    ):
        queryset = filter_payment_provider_compliance_records(
            review_overdue=False
        )

        assert queryset.count() == 3
        assert not queryset.filter(
            title__in=[
                "Security control failure",
                "AML remediation required",
                "Data protection remediation",
            ]
        ).exists()

    @pytest.mark.parametrize(
        ("search_term", "expected_title"),
        [
            ("PCI certification", "PCI certification"),
            ("PCI compliance", "PCI certification"),
            ("PCI-DSS-01", "PCI certification"),
            ("Payment Card Industry", "PCI certification"),
            ("NG", "PCI certification"),
            ("REF-PCI-001", "PCI certification"),
            ("CERT-PCI-001", "PCI certification"),
            ("regulatory_import", "PCI certification"),
            ("EXT-COMP-001", "PCI certification"),
            ("Annual certification", "PCI certification"),
        ],
    )
    def test_search_matches_supported_fields(
        self,
        compliance_records,
        search_term,
        expected_title,
    ):
        queryset = filter_payment_provider_compliance_records(search=search_term)

        assert expected_title in queryset.values_list("title", flat=True)

    def test_search_matches_provider_name_or_code(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = filter_payment_provider_compliance_records(
            search=payment_provider.name
        )

        assert queryset.count() == 5

    def test_search_ignores_empty_whitespace(self, compliance_records):
        queryset = filter_payment_provider_compliance_records(search="   ")

        assert queryset.count() == 6

    def test_unknown_filter_raises_value_error(self):
        with pytest.raises(ValueError, match="Unsupported compliance record filter"):
            filter_payment_provider_compliance_records(unrecognized_filter=True)

    def test_multiple_filters_are_combined(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = filter_payment_provider_compliance_records(
            payment_provider=payment_provider,
            record_type="CERTIFICATION",
            status="COMPLIANT",
            jurisdiction="NG",
            has_certificate=True,
        )

        assert queryset.count() == 1
        assert queryset.get().title == "PCI certification"


@pytest.mark.django_db
class TestGetPaymentProviderComplianceRecords:
    def test_returns_filtered_records(self, compliance_records):
        queryset = get_payment_provider_compliance_records(status="COMPLIANT")

        assert queryset.count() == 2

    def test_applies_single_allowed_ordering(self, compliance_records):
        queryset = get_payment_provider_compliance_records(ordering="title")

        assert list(queryset.values_list("title", flat=True)) == sorted(
            [
                record.title
                for record in compliance_records.values()
            ]
        )

    def test_applies_multiple_allowed_ordering_fields(
        self,
        compliance_records,
    ):
        queryset = get_payment_provider_compliance_records(
            ordering=["status", "-title"]
        )

        expected = sorted(
            queryset,
            key=lambda record: (record.status, record.title),
        )
        expected = sorted(
            expected,
            key=lambda record: record.status,
        )

        assert list(queryset) == expected

    def test_ignores_unsupported_ordering_fields(self, compliance_records):
        queryset = get_payment_provider_compliance_records(
            ordering="payment_provider__name"
        )

        assert queryset.count() == 6

    def test_uses_default_ordering_when_no_valid_ordering_is_supplied(
        self,
        compliance_records,
    ):
        queryset = get_payment_provider_compliance_records(
            ordering="unsupported"
        )

        records = list(queryset)
        expected = sorted(
            records,
            key=lambda record: (record.created_at, str(record.id)),
            reverse=True,
        )

        assert records == expected

    def test_returns_queryset(self, compliance_records):
        assert isinstance(get_payment_provider_compliance_records(), QuerySet)


@pytest.mark.django_db
class TestPaymentProviderComplianceRecordLookups:
    def test_get_by_primary_key(self, compliance_records):
        record = compliance_records["compliant"]

        assert get_payment_provider_compliance_record(record.pk) == record

    @pytest.mark.parametrize("invalid_id", [None, "", "not-a-uuid", 123])
    def test_invalid_primary_key_returns_none(self, invalid_id):
        assert get_payment_provider_compliance_record(invalid_id) is None

    def test_missing_primary_key_returns_none(self):
        from uuid import uuid4

        assert get_payment_provider_compliance_record(uuid4()) is None

    def test_get_for_provider(self, payment_provider, compliance_records):
        queryset = get_payment_provider_compliance_records_for_provider(
            payment_provider
        )

        assert queryset.count() == 5
        assert all(
            record.payment_provider_id == payment_provider.pk
            for record in queryset
        )

    def test_get_for_provider_id(self, payment_provider, compliance_records):
        queryset = get_payment_provider_compliance_records_for_provider_id(
            payment_provider.pk
        )

        assert queryset.count() == 5

    @pytest.mark.parametrize(
        ("selector", "value", "expected_title"),
        [
            (
                get_payment_provider_compliance_records_for_record_type,
                " certification ",
                "PCI certification",
            ),
            (
                get_payment_provider_compliance_records_for_status,
                " compliant ",
                "PCI certification",
            ),
            (
                get_payment_provider_compliance_records_for_severity,
                " low ",
                "PCI certification",
            ),
            (
                get_payment_provider_compliance_records_for_authority_type,
                " regulator ",
                "PCI certification",
            ),
            (
                get_payment_provider_compliance_records_for_verification_status,
                " verified ",
                "PCI certification",
            ),
        ],
    )
    def test_get_by_choice_field(
        self,
        compliance_records,
        selector,
        value,
        expected_title,
    ):
        queryset = selector(value)

        assert queryset.count() == 1
        assert queryset.get().title == expected_title

    @pytest.mark.parametrize(
        ("selector", "value"),
        [
            (get_payment_provider_compliance_records_for_owner, None),
            (get_payment_provider_compliance_records_for_verifier, None),
        ],
    )
    def test_get_by_user_relationship(
        self,
        compliance_records,
        selector,
        value,
    ):
        assert selector(value).count() == 6

    def test_get_by_owner_id(self, compliance_records):
        assert get_payment_provider_compliance_records_for_owner_id(
            None
        ).count() == 6

    def test_get_by_verifier_id(self, compliance_records):
        assert get_payment_provider_compliance_records_for_verifier_id(
            None
        ).count() == 6

    @pytest.mark.parametrize(
        ("selector", "value", "expected_title"),
        [
            (
                get_payment_provider_compliance_records_for_jurisdiction,
                " ng ",
                "PCI certification",
            ),
            (
                get_payment_provider_compliance_records_for_requirement_code,
                " pci-dss-01 ",
                "PCI certification",
            ),
            (
                get_payment_provider_compliance_records_for_reference_number,
                " ref-pci-001 ",
                "PCI certification",
            ),
            (
                get_payment_provider_compliance_records_for_certificate_number,
                " cert-pci-001 ",
                "PCI certification",
            ),
            (
                get_payment_provider_compliance_records_for_external_id,
                " ext-comp-001 ",
                "PCI certification",
            ),
        ],
    )
    def test_get_by_identifier(
        self,
        compliance_records,
        selector,
        value,
        expected_title,
    ):
        queryset = selector(value)

        assert queryset.count() == 1
        assert queryset.get().title == expected_title

    def test_identifier_selector_can_scope_to_provider(
        self,
        payment_provider,
        another_payment_provider,
        compliance_records,
    ):
        queryset = get_payment_provider_compliance_records_for_jurisdiction(
            "NG",
            payment_provider=payment_provider,
        )

        assert queryset.count() == 2
        assert all(
            record.payment_provider_id == payment_provider.pk
            for record in queryset
        )

    def test_choice_selector_can_scope_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = get_payment_provider_compliance_records_for_status(
            "COMPLIANT",
            payment_provider=payment_provider,
        )

        assert queryset.count() == 1
        assert queryset.get().title == "PCI certification"


@pytest.mark.django_db
class TestPaymentProviderComplianceRecordStatusLists:
    def test_list_compliant_records(self, payment_provider, compliance_records):
        queryset = list_payment_provider_compliant_records()

        assert set(queryset.values_list("title", flat=True)) == {
            "PCI certification",
            "Other provider license",
        }

    def test_list_compliant_records_scoped_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = list_payment_provider_compliant_records(
            payment_provider=payment_provider
        )

        assert queryset.count() == 1
        assert queryset.get().title == "PCI certification"

    def test_list_non_compliant_records(self, compliance_records):
        queryset = list_payment_provider_non_compliant_records()

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "AML remediation required",
        }

    def test_list_remediation_records(self, compliance_records):
        queryset = list_payment_provider_remediation_records()

        assert queryset.count() == 1
        assert queryset.get().title == "Data protection remediation"

    def test_list_pending_records(self, compliance_records):
        queryset = list_payment_provider_pending_compliance_records()

        assert set(queryset.values_list("title", flat=True)) == {
            "Internal policy review"
        }

    def test_list_unverified_records(self, compliance_records):
        queryset = list_payment_provider_unverified_compliance_records()

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "AML remediation required",
            "Data protection remediation",
            "Internal policy review",
        }

    def test_list_failed_verification_records(self, compliance_records):
        queryset = list_payment_provider_failed_verification_records()

        assert queryset.count() == 1
        assert queryset.get().title == "Security control failure"

    def test_list_critical_records(self, compliance_records):
        queryset = list_payment_provider_critical_compliance_records()

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "Other provider license",
        }

    def test_list_high_risk_records(self, compliance_records):
        queryset = list_payment_provider_high_risk_compliance_records()

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "AML remediation required",
            "Other provider license",
        }


@pytest.mark.django_db
class TestPaymentProviderComplianceRecordExpiry:
    def test_list_expired_records(self, compliance_records):
        queryset = list_payment_provider_expired_compliance_records()

        assert queryset.count() == 1
        assert queryset.get().title == "Security control failure"

    def test_list_expired_records_at_custom_time(self, compliance_records):
        at = timezone.now() + timedelta(days=20)

        queryset = list_payment_provider_expired_compliance_records(at=at)

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "AML remediation required",
        }

    def test_list_expired_records_scoped_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = list_payment_provider_expired_compliance_records(
            payment_provider=payment_provider
        )

        assert queryset.count() == 1

    def test_list_expiring_records_uses_default_next_thirty_days(
        self,
        compliance_records,
    ):
        queryset = list_payment_provider_expiring_compliance_records()

        assert queryset.count() == 1
        assert queryset.get().title == "AML remediation required"

    def test_list_expiring_records_with_custom_window(self, compliance_records):
        now = timezone.now()

        queryset = list_payment_provider_expiring_compliance_records(
            after=now + timedelta(days=5),
            before=now + timedelta(days=70),
        )

        assert set(queryset.values_list("title", flat=True)) == {
            "PCI certification",
            "AML remediation required",
        }

    def test_list_expiring_records_scoped_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = list_payment_provider_expiring_compliance_records(
            payment_provider=payment_provider
        )

        assert queryset.count() == 1


@pytest.mark.django_db
class TestPaymentProviderComplianceRecordReviews:
    def test_list_reviews_due(self, compliance_records):
        queryset = list_payment_provider_compliance_reviews_due()

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "AML remediation required",
            "Data protection remediation",
        }

    def test_list_reviews_due_at_custom_time(self, compliance_records):
        at = timezone.now() - timedelta(days=1, seconds=1)

        queryset = list_payment_provider_compliance_reviews_due(at=at)

        assert queryset.count() == 0

    def test_list_reviews_due_scoped_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = list_payment_provider_compliance_reviews_due(
            payment_provider=payment_provider
        )

        assert queryset.count() == 3

    def test_list_reviews_overdue(self, compliance_records):
        queryset = list_payment_provider_compliance_reviews_overdue()

        assert set(queryset.values_list("title", flat=True)) == {
            "Security control failure",
            "AML remediation required",
            "Data protection remediation",
        }

    def test_list_reviews_overdue_at_custom_time(self, compliance_records):
        at = timezone.now() - timedelta(days=10)

        queryset = list_payment_provider_compliance_reviews_overdue(at=at)

        assert queryset.count() == 0

    def test_list_reviews_overdue_scoped_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = list_payment_provider_compliance_reviews_overdue(
            payment_provider=payment_provider
        )

        assert queryset.count() == 3


@pytest.mark.django_db
class TestRecentPaymentProviderComplianceRecords:
    def test_returns_recent_records(self, compliance_records):
        queryset = list_recent_payment_provider_compliance_records()

        assert queryset.count() == 6

    def test_respects_limit(self, compliance_records):
        queryset = list_recent_payment_provider_compliance_records(limit=2)

        assert queryset.count() == 2

    def test_limit_zero_returns_empty_queryset(self, compliance_records):
        queryset = list_recent_payment_provider_compliance_records(limit=0)

        assert isinstance(queryset, QuerySet)
        assert queryset.count() == 0

    def test_negative_limit_returns_empty_queryset(self, compliance_records):
        assert list_recent_payment_provider_compliance_records(
            limit=-1
        ).count() == 0

    @pytest.mark.parametrize("invalid_limit", ["10", 1.5, None])
    def test_non_integer_limit_raises_value_error(self, invalid_limit):
        with pytest.raises(ValueError, match="limit must be an integer"):
            list_recent_payment_provider_compliance_records(limit=invalid_limit)

    def test_scopes_recent_records_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = list_recent_payment_provider_compliance_records(
            payment_provider=payment_provider,
            limit=100,
        )

        assert queryset.count() == 5

    def test_recent_records_are_ordered_newest_first(self, compliance_records):
        records = list(list_recent_payment_provider_compliance_records())

        expected = sorted(
            records,
            key=lambda record: (record.created_at, str(record.id)),
            reverse=True,
        )

        assert records == expected


@pytest.mark.django_db
class TestPaymentProviderComplianceRecordStatistics:
    def test_statistics_include_expected_keys(self, compliance_records):
        statistics = get_payment_provider_compliance_record_statistics()

        assert set(statistics) == {
            "total",
            "by_record_type",
            "by_status",
            "by_severity",
            "by_authority_type",
            "by_verification_status",
            "compliant",
            "non_compliant",
            "expired",
            "expiring_soon",
            "review_due",
            "critical",
        }

    def test_statistics_total_and_grouped_counts(self, compliance_records):
        statistics = get_payment_provider_compliance_record_statistics()

        assert statistics["total"] == 6
        assert statistics["by_record_type"][
            PaymentProviderComplianceRecord.RecordType.CERTIFICATION
        ] == 1
        assert statistics["by_status"][
            PaymentProviderComplianceRecord.Status.COMPLIANT
        ] == 2
        assert statistics["by_severity"][
            PaymentProviderComplianceRecord.Severity.CRITICAL
        ] == 2
        assert statistics["by_authority_type"][
            PaymentProviderComplianceRecord.AuthorityType.REGULATOR
        ] == 5
        assert statistics["by_verification_status"][
            PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED
        ] == 3

    def test_statistics_calculate_aggregate_counts(self, compliance_records):
        statistics = get_payment_provider_compliance_record_statistics()

        assert statistics["compliant"] == 2
        assert statistics["non_compliant"] == 2
        assert statistics["expired"] == 1
        assert statistics["expiring_soon"] == 1
        assert statistics["review_due"] == 3
        assert statistics["critical"] == 2

    def test_statistics_can_be_scoped_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        statistics = get_payment_provider_compliance_record_statistics(
            payment_provider=payment_provider
        )

        assert statistics["total"] == 5
        assert statistics["compliant"] == 1
        assert statistics["critical"] == 1

    def test_statistics_for_empty_database(self):
        statistics = get_payment_provider_compliance_record_statistics()

        assert statistics["total"] == 0
        assert statistics["compliant"] == 0
        assert statistics["non_compliant"] == 0
        assert statistics["expired"] == 0
        assert statistics["expiring_soon"] == 0
        assert statistics["review_due"] == 0
        assert statistics["critical"] == 0
        assert statistics["by_record_type"] == {}


@pytest.mark.django_db
class TestPaymentProviderComplianceRecordCounts:
    def test_count_all_records(self, compliance_records):
        assert count_payment_provider_compliance_records() == 6

    def test_count_with_filters(self, compliance_records):
        assert count_payment_provider_compliance_records(
            status="COMPLIANT"
        ) == 2

    def test_count_scoped_to_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        assert count_payment_provider_compliance_records(
            payment_provider=payment_provider
        ) == 5

    def test_count_combines_provider_and_filters(
        self,
        payment_provider,
        compliance_records,
    ):
        assert count_payment_provider_compliance_records(
            payment_provider=payment_provider,
            status="COMPLIANT",
            severity="LOW",
        ) == 1

    def test_count_rejects_unsupported_filter(self):
        with pytest.raises(ValueError, match="Unsupported compliance record filter"):
            count_payment_provider_compliance_records(unsupported=True)


@pytest.mark.django_db
class TestPaymentProviderComplianceRecordExport:
    def test_export_returns_lazy_queryset(self, compliance_records):
        queryset = list_payment_provider_compliance_records_for_export()

        assert isinstance(queryset, QuerySet)
        assert queryset.count() == 6

    def test_export_filters_by_provider(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = list_payment_provider_compliance_records_for_export(
            payment_provider=payment_provider
        )

        assert queryset.count() == 5

    def test_export_filters_by_record_type(self, compliance_records):
        queryset = list_payment_provider_compliance_records_for_export(
            record_type="CERTIFICATION"
        )

        assert queryset.count() == 1
        assert queryset.get().title == "PCI certification"

    def test_export_filters_by_status_and_severity(self, compliance_records):
        queryset = list_payment_provider_compliance_records_for_export(
            status="COMPLIANT",
            severity="LOW",
        )

        assert queryset.count() == 1
        assert queryset.get().title == "PCI certification"

    def test_export_filters_by_jurisdiction(self, compliance_records):
        queryset = list_payment_provider_compliance_records_for_export(
            jurisdiction="NG"
        )

        assert queryset.count() == 2

    def test_export_filters_by_creation_date(self, compliance_records):
        now = timezone.now()

        queryset = list_payment_provider_compliance_records_for_export(
            created_after=now - timedelta(days=1),
            created_before=now + timedelta(days=1),
        )

        assert queryset.count() == 6

    def test_export_filters_by_expiry_date(self, compliance_records):
        now = timezone.now()

        queryset = list_payment_provider_compliance_records_for_export(
            expires_after=now - timedelta(days=10),
            expires_before=now + timedelta(days=90),
        )

        assert queryset.count() == 2

    def test_export_combines_multiple_filters(
        self,
        payment_provider,
        compliance_records,
    ):
        queryset = list_payment_provider_compliance_records_for_export(
            payment_provider=payment_provider,
            record_type="CERTIFICATION",
            status="COMPLIANT",
            severity="LOW",
            jurisdiction="NG",
        )

        assert queryset.count() == 1
        assert queryset.get().title == "PCI certification"

    def test_export_is_ordered_newest_first(self, compliance_records):
        records = list(list_payment_provider_compliance_records_for_export())

        expected = sorted(
            records,
            key=lambda record: (record.created_at, str(record.id)),
            reverse=True,
        )

        assert records == expected