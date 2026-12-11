from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_compliance_record import (
    PaymentProviderComplianceRecord,
)
from core.finance.payment_providers.tests.factories.payment_provider_compliance_record_factory import (
    PaymentProviderComplianceRecordFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def compliance_record():
    return PaymentProviderComplianceRecordFactory()


class TestPaymentProviderComplianceRecordFactory:
    def test_factory_creates_persisted_record(self, compliance_record):
        assert compliance_record.pk is not None
        assert compliance_record.payment_provider_id is not None
        assert PaymentProviderComplianceRecord.objects.filter(
            pk=compliance_record.pk
        ).exists()

    def test_factory_uses_expected_defaults(self, compliance_record):
        assert (
            compliance_record.record_type
            == PaymentProviderComplianceRecord.RecordType.REGULATORY_REQUIREMENT
        )
        assert compliance_record.status == PaymentProviderComplianceRecord.Status.PENDING
        assert compliance_record.severity == PaymentProviderComplianceRecord.Severity.INFO
        assert (
            compliance_record.authority_type
            == PaymentProviderComplianceRecord.AuthorityType.REGULATOR
        )
        assert (
            compliance_record.verification_status
            == PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED
        )

    def test_factory_creates_independent_json_values(self):
        first = PaymentProviderComplianceRecordFactory()
        second = PaymentProviderComplianceRecordFactory()

        assert first.findings == []
        assert second.findings == []
        assert first.findings is not second.findings

        assert first.remediation_plan == {}
        assert second.remediation_plan == {}
        assert first.remediation_plan is not second.remediation_plan

        assert first.evidence == []
        assert second.evidence == []
        assert first.evidence is not second.evidence

        assert first.metadata == {}
        assert second.metadata == {}
        assert first.metadata is not second.metadata

        assert first.tags == ["compliance", "regulatory"]
        assert second.tags == ["compliance", "regulatory"]
        assert first.tags is not second.tags

    def test_factory_supports_field_overrides(self):
        record = PaymentProviderComplianceRecordFactory(
            record_type=PaymentProviderComplianceRecord.RecordType.CERTIFICATION,
            status=PaymentProviderComplianceRecord.Status.COMPLIANT,
            severity=PaymentProviderComplianceRecord.Severity.HIGH,
            title="PCI DSS Certification",
            jurisdiction="US",
            certificate_number="PCI-2026-001",
        )

        assert record.record_type == PaymentProviderComplianceRecord.RecordType.CERTIFICATION
        assert record.status == PaymentProviderComplianceRecord.Status.COMPLIANT
        assert record.severity == PaymentProviderComplianceRecord.Severity.HIGH
        assert record.title == "PCI DSS Certification"
        assert record.jurisdiction == "US"
        assert record.certificate_number == "PCI-2026-001"


class TestPaymentProviderComplianceRecordModel:
    def test_creates_record_with_required_relationship(self, compliance_record):
        assert compliance_record.payment_provider is not None
        assert compliance_record.payment_provider.compliance_records.filter(
            pk=compliance_record.pk
        ).exists()

    def test_uses_uuid_primary_key(self, compliance_record):
        assert compliance_record.pk is not None
        assert len(str(compliance_record.pk)) == 36

    def test_string_representation(self, compliance_record):
        expected = (
            f"{compliance_record.title} - {compliance_record.payment_provider} "
            f"({compliance_record.get_status_display()})"
        )

        assert str(compliance_record) == expected

    def test_default_values_are_applied(self):
        record = PaymentProviderComplianceRecordFactory.build()

        assert record.status == PaymentProviderComplianceRecord.Status.PENDING
        assert record.severity == PaymentProviderComplianceRecord.Severity.INFO
        assert record.authority_type == PaymentProviderComplianceRecord.AuthorityType.REGULATOR
        assert (
            record.verification_status
            == PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED
        )
        assert record.verified_by is None
        assert record.owner is None
        assert record.verified_at is None
        assert record.issued_at is None
        assert record.effective_at is None
        assert record.expires_at is None
        assert record.last_reviewed_at is None

    def test_created_and_updated_timestamps_are_populated(self, compliance_record):
        assert compliance_record.created_at is not None
        assert compliance_record.updated_at is not None

    def test_updated_at_changes_when_record_is_saved(self, compliance_record):
        original_updated_at = compliance_record.updated_at

        compliance_record.title = "Updated compliance record"
        compliance_record.save()

        compliance_record.refresh_from_db()

        assert compliance_record.updated_at >= original_updated_at
        assert compliance_record.title == "Updated compliance record"

    def test_model_ordering_is_newest_first(self):
        first = PaymentProviderComplianceRecordFactory()
        second = PaymentProviderComplianceRecordFactory()

        records = list(PaymentProviderComplianceRecord.objects.filter(
            payment_provider=first.payment_provider
        ))

        assert records[0].created_at >= records[-1].created_at
        assert second.pk is not None

    def test_verbose_names(self):
        assert PaymentProviderComplianceRecord._meta.verbose_name == (
            "Payment Provider Compliance Record"
        )
        assert PaymentProviderComplianceRecord._meta.verbose_name_plural == (
            "Payment Provider Compliance Records"
        )

    def test_foreign_key_related_name(self, compliance_record):
        assert compliance_record.payment_provider.compliance_records.filter(
            pk=compliance_record.pk
        ).exists()

    def test_nullable_user_relationships(self, compliance_record):
        assert compliance_record.owner is None
        assert compliance_record.verified_by is None

    def test_user_relationships_use_set_null_on_delete(self):
        owner_field = PaymentProviderComplianceRecord._meta.get_field("owner")
        verified_by_field = PaymentProviderComplianceRecord._meta.get_field(
            "verified_by"
        )

        assert owner_field.null is True
        assert owner_field.remote_field.on_delete.__name__ == "SET_NULL"
        assert verified_by_field.null is True
        assert verified_by_field.remote_field.on_delete.__name__ == "SET_NULL"

    def test_payment_provider_relationship_uses_protect(self):
        provider_field = PaymentProviderComplianceRecord._meta.get_field(
            "payment_provider"
        )

        assert provider_field.remote_field.on_delete.__name__ == "PROTECT"
        assert provider_field.remote_field.related_name == "compliance_records"


class TestPaymentProviderComplianceRecordChoices:
    @pytest.mark.parametrize(
        "record_type",
        PaymentProviderComplianceRecord.RecordType.values,
    )
    def test_accepts_every_record_type(self, record_type, compliance_record):
        compliance_record.record_type = record_type

        compliance_record.full_clean()

        assert compliance_record.record_type == record_type

    @pytest.mark.parametrize(
        "status",
        PaymentProviderComplianceRecord.Status.values,
    )
    def test_accepts_every_status(self, status, compliance_record):
        compliance_record.status = status

        compliance_record.full_clean()

        assert compliance_record.status == status

    @pytest.mark.parametrize(
        "severity",
        PaymentProviderComplianceRecord.Severity.values,
    )
    def test_accepts_every_severity(self, severity, compliance_record):
        compliance_record.severity = severity

        compliance_record.full_clean()

        assert compliance_record.severity == severity

    @pytest.mark.parametrize(
        "authority_type",
        PaymentProviderComplianceRecord.AuthorityType.values,
    )
    def test_accepts_every_authority_type(self, authority_type, compliance_record):
        compliance_record.authority_type = authority_type

        compliance_record.full_clean()

        assert compliance_record.authority_type == authority_type

    @pytest.mark.parametrize(
        "verification_status",
        PaymentProviderComplianceRecord.VerificationStatus.values,
    )
    def test_accepts_every_verification_status(
        self,
        verification_status,
        compliance_record,
    ):
        compliance_record.verification_status = verification_status

        compliance_record.full_clean()

        assert compliance_record.verification_status == verification_status

    @pytest.mark.parametrize(
        ("field_name", "invalid_value"),
        [
            ("record_type", "INVALID_RECORD_TYPE"),
            ("status", "INVALID_STATUS"),
            ("severity", "INVALID_SEVERITY"),
            ("authority_type", "INVALID_AUTHORITY"),
            ("verification_status", "INVALID_VERIFICATION_STATUS"),
        ],
    )
    def test_rejects_invalid_choice_values(
        self,
        compliance_record,
        field_name,
        invalid_value,
    ):
        setattr(compliance_record, field_name, invalid_value)

        with pytest.raises(ValidationError) as exc_info:
            compliance_record.full_clean()

        assert field_name in exc_info.value.message_dict

    def test_save_normalizes_choice_values(self, compliance_record):
        compliance_record.record_type = " certification "
        compliance_record.status = " compliant "
        compliance_record.severity = " high "
        compliance_record.authority_type = " regulator "
        compliance_record.verification_status = " verified"

        compliance_record.verified_at = timezone.now()
        compliance_record.save()

        compliance_record.refresh_from_db()

        assert compliance_record.record_type == "CERTIFICATION"
        assert compliance_record.status == "COMPLIANT"
        assert compliance_record.severity == "HIGH"
        assert compliance_record.authority_type == "REGULATOR"
        assert compliance_record.verification_status == "VERIFIED"


class TestPaymentProviderComplianceRecordTextFields:
    @pytest.mark.parametrize(
        "field_name",
        [
            "title",
            "requirement_code",
            "requirement_name",
            "authority_name",
            "jurisdiction",
            "reference_number",
            "certificate_number",
            "source",
            "external_id",
        ],
    )
    def test_save_strips_text_fields(self, compliance_record, field_name):
        original_value = getattr(compliance_record, field_name)
        value = original_value or "  Example compliance value  "

        setattr(compliance_record, field_name, f"  {value}  ")
        compliance_record.save()
        compliance_record.refresh_from_db()

        assert getattr(compliance_record, field_name) == value.strip()

    @pytest.mark.parametrize(
        "field_name",
        [
            "title",
            "requirement_code",
            "requirement_name",
            "authority_name",
            "jurisdiction",
            "reference_number",
            "certificate_number",
            "source",
            "external_id",
        ],
    )
    def test_full_clean_rejects_leading_or_trailing_whitespace(
        self,
        compliance_record,
        field_name,
    ):
        setattr(compliance_record, field_name, "  invalid whitespace  ")

        with pytest.raises(ValidationError) as exc_info:
            compliance_record.full_clean()

        assert field_name in exc_info.value.message_dict

    @pytest.mark.parametrize("title", ["", " ", "   "])
    def test_requires_non_empty_title(self, compliance_record, title):
        compliance_record.title = title

        with pytest.raises(ValidationError) as exc_info:
            compliance_record.full_clean()

        assert "title" in exc_info.value.message_dict

    def test_description_and_notes_can_be_blank(self, compliance_record):
        compliance_record.description = ""
        compliance_record.notes = ""

        compliance_record.full_clean()

        assert compliance_record.description == ""
        assert compliance_record.notes == ""


class TestPaymentProviderComplianceRecordDateValidation:
    def test_accepts_valid_issue_effective_and_expiry_dates(
        self,
        compliance_record,
    ):
        now = timezone.now()
        compliance_record.issued_at = now
        compliance_record.effective_at = now + timedelta(days=1)
        compliance_record.expires_at = now + timedelta(days=365)

        compliance_record.full_clean()

    def test_rejects_effective_date_before_issue_date(self, compliance_record):
        now = timezone.now()
        compliance_record.issued_at = now
        compliance_record.effective_at = now - timedelta(days=1)

        with pytest.raises(ValidationError) as exc_info:
            compliance_record.full_clean()

        assert "effective_at" in exc_info.value.message_dict

    def test_rejects_expiry_before_effective_date(self, compliance_record):
        now = timezone.now()
        compliance_record.effective_at = now
        compliance_record.expires_at = now - timedelta(days=1)

        with pytest.raises(ValidationError) as exc_info:
            compliance_record.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_allows_equal_issue_and_effective_dates(self, compliance_record):
        now = timezone.now()
        compliance_record.issued_at = now
        compliance_record.effective_at = now

        compliance_record.full_clean()

    def test_allows_equal_effective_and_expiry_dates(self, compliance_record):
        now = timezone.now()
        compliance_record.effective_at = now
        compliance_record.expires_at = now

        compliance_record.full_clean()

    def test_allows_missing_optional_dates(self, compliance_record):
        compliance_record.issued_at = None
        compliance_record.effective_at = None
        compliance_record.expires_at = None
        compliance_record.last_reviewed_at = None
        compliance_record.next_review_at = None

        compliance_record.full_clean()

    def test_verified_timestamp_requires_verified_status(self, compliance_record):
        compliance_record.verified_at = timezone.now()
        compliance_record.verification_status = (
            PaymentProviderComplianceRecord.VerificationStatus.PENDING
        )

        with pytest.raises(ValidationError) as exc_info:
            compliance_record.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_verified_timestamp_is_valid_with_verified_status(
        self,
        compliance_record,
    ):
        compliance_record.verified_at = timezone.now()
        compliance_record.verification_status = (
            PaymentProviderComplianceRecord.VerificationStatus.VERIFIED
        )

        compliance_record.full_clean()

    def test_verified_status_can_have_no_verification_timestamp(
        self,
        compliance_record,
    ):
        compliance_record.verification_status = (
            PaymentProviderComplianceRecord.VerificationStatus.VERIFIED
        )
        compliance_record.verified_at = None

        compliance_record.full_clean()


class TestPaymentProviderComplianceRecordJSONFields:
    @pytest.mark.parametrize(
        ("field_name", "valid_value"),
        [
            ("findings", []),
            ("remediation_plan", {}),
            ("evidence", []),
            ("metadata", {}),
            ("tags", []),
        ],
    )
    def test_accepts_expected_json_container_types(
        self,
        compliance_record,
        field_name,
        valid_value,
    ):
        setattr(compliance_record, field_name, valid_value)

        compliance_record.full_clean()

    @pytest.mark.parametrize(
        ("field_name", "invalid_value"),
        [
            ("findings", {}),
            ("findings", "not a list"),
            ("remediation_plan", []),
            ("remediation_plan", "not a dictionary"),
            ("evidence", {}),
            ("evidence", "not a list"),
            ("metadata", []),
            ("metadata", "not a dictionary"),
            ("tags", {}),
            ("tags", "not a list"),
        ],
    )
    def test_rejects_invalid_json_container_types(
        self,
        compliance_record,
        field_name,
        invalid_value,
    ):
        setattr(compliance_record, field_name, invalid_value)

        with pytest.raises(ValidationError) as exc_info:
            compliance_record.full_clean()

        assert field_name in exc_info.value.message_dict

    def test_persists_nested_findings(self, compliance_record):
        compliance_record.findings = [
            {
                "code": "MISSING_CONTROL",
                "severity": "HIGH",
                "description": "A required control is not documented.",
                "details": {
                    "affected_process": "transaction monitoring",
                    "count": 2,
                },
            }
        ]
        compliance_record.save()

        compliance_record.refresh_from_db()

        assert compliance_record.findings[0]["code"] == "MISSING_CONTROL"
        assert compliance_record.findings[0]["details"]["count"] == 2

    def test_persists_remediation_plan(self, compliance_record):
        compliance_record.remediation_plan = {
            "owner": "Compliance Team",
            "actions": [
                {
                    "description": "Document the missing control.",
                    "status": "IN_PROGRESS",
                    "target_date": "2026-12-31",
                }
            ],
        }
        compliance_record.save()

        compliance_record.refresh_from_db()

        assert compliance_record.remediation_plan["owner"] == "Compliance Team"
        assert (
            compliance_record.remediation_plan["actions"][0]["status"]
            == "IN_PROGRESS"
        )

    def test_persists_evidence_references(self, compliance_record):
        compliance_record.evidence = [
            {
                "document_id": "DOC-001",
                "storage_reference": "secure://compliance/DOC-001",
                "document_type": "CERTIFICATE",
            }
        ]
        compliance_record.save()

        compliance_record.refresh_from_db()

        assert compliance_record.evidence[0]["document_id"] == "DOC-001"

    def test_persists_metadata_and_tags(self, compliance_record):
        compliance_record.metadata = {
            "integration": "compliance_platform",
            "review_version": 3,
        }
        compliance_record.tags = ["pci", "annual-review", "regulatory"]
        compliance_record.save()

        compliance_record.refresh_from_db()

        assert compliance_record.metadata["review_version"] == 3
        assert compliance_record.tags == ["pci", "annual-review", "regulatory"]


class TestPaymentProviderComplianceRecordDatabaseConstraints:
    def test_database_rejects_invalid_record_type(self, compliance_record):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderComplianceRecord.objects.filter(
                    pk=compliance_record.pk
                ).update(record_type="INVALID")

    def test_database_rejects_invalid_status(self, compliance_record):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderComplianceRecord.objects.filter(
                    pk=compliance_record.pk
                ).update(status="INVALID")

    def test_database_rejects_invalid_severity(self, compliance_record):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderComplianceRecord.objects.filter(
                    pk=compliance_record.pk
                ).update(severity="INVALID")

    def test_database_rejects_invalid_authority_type(self, compliance_record):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderComplianceRecord.objects.filter(
                    pk=compliance_record.pk
                ).update(authority_type="INVALID")

    def test_database_rejects_invalid_verification_status(self, compliance_record):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderComplianceRecord.objects.filter(
                    pk=compliance_record.pk
                ).update(verification_status="INVALID")

    def test_database_rejects_issue_date_after_effective_date(
        self,
        compliance_record,
    ):
        now = timezone.now()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderComplianceRecord.objects.filter(
                    pk=compliance_record.pk
                ).update(
                    issued_at=now,
                    effective_at=now - timedelta(days=1),
                )

    def test_database_rejects_expiry_before_effective_date(
        self,
        compliance_record,
    ):
        now = timezone.now()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderComplianceRecord.objects.filter(
                    pk=compliance_record.pk
                ).update(
                    effective_at=now,
                    expires_at=now - timedelta(days=1),
                )

    def test_database_rejects_verification_timestamp_without_verified_status(
        self,
        compliance_record,
    ):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderComplianceRecord.objects.filter(
                    pk=compliance_record.pk
                ).update(
                    verified_at=timezone.now(),
                    verification_status=(
                        PaymentProviderComplianceRecord.VerificationStatus.PENDING
                    ),
                )

    def test_database_accepts_verified_timestamp_with_verified_status(
        self,
        compliance_record,
    ):
        compliance_record.verified_at = timezone.now()
        compliance_record.verification_status = (
            PaymentProviderComplianceRecord.VerificationStatus.VERIFIED
        )
        compliance_record.save()

        compliance_record.refresh_from_db()

        assert compliance_record.verified_at is not None
        assert (
            compliance_record.verification_status
            == PaymentProviderComplianceRecord.VerificationStatus.VERIFIED
        )


class TestPaymentProviderComplianceRecordMetadata:
    def test_declares_expected_indexes(self):
        index_names = {
            index.name
            for index in PaymentProviderComplianceRecord._meta.indexes
        }

        assert {
            "pp_comp_provider_type_idx",
            "pp_comp_provider_exp_idx",
            "pp_comp_provider_sev_idx",
            "pp_comp_provider_ver_idx",
            "pp_comp_juris_type_idx",
            "pp_comp_review_status_idx",
        }.issubset(index_names)

    def test_declares_expected_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderComplianceRecord._meta.constraints
        }

        assert {
            "pp_comp_record_type_valid",
            "pp_comp_status_valid",
            "pp_comp_severity_valid",
            "pp_comp_authority_valid",
            "pp_comp_verification_valid",
            "pp_comp_issued_effective_valid",
            "pp_comp_effective_expiry_valid",
            "pp_comp_verified_at_valid",
        }.issubset(constraint_names)

    def test_ordering_is_newest_first(self):
        assert PaymentProviderComplianceRecord._meta.ordering == (
            "-created_at",
            "-id",
        )

    def test_payment_provider_field_is_required(self):
        field = PaymentProviderComplianceRecord._meta.get_field(
            "payment_provider"
        )

        assert field.null is False
        assert field.blank is False

    def test_expiry_and_review_fields_are_indexed(self):
        expires_at_field = PaymentProviderComplianceRecord._meta.get_field(
            "expires_at"
        )
        next_review_field = PaymentProviderComplianceRecord._meta.get_field(
            "next_review_at"
        )

        assert expires_at_field.db_index is True
        assert next_review_field.db_index is True

    def test_record_type_and_status_fields_are_indexed(self):
        record_type_field = PaymentProviderComplianceRecord._meta.get_field(
            "record_type"
        )
        status_field = PaymentProviderComplianceRecord._meta.get_field(
            "status"
        )

        assert record_type_field.db_index is True
        assert status_field.db_index is True