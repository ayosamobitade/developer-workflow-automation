import factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_compliance_record import (
    PaymentProviderComplianceRecord,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderComplianceRecordFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentProviderComplianceRecord

    payment_provider = factory.SubFactory(PaymentProviderFactory)

    record_type = PaymentProviderComplianceRecord.RecordType.REGULATORY_REQUIREMENT
    status = PaymentProviderComplianceRecord.Status.PENDING
    severity = PaymentProviderComplianceRecord.Severity.INFO

    title = factory.Sequence(
        lambda n: f"Payment Provider Compliance Record {n + 1}"
    )
    description = factory.Faker("paragraph")

    requirement_code = factory.Sequence(
        lambda n: f"COMPLIANCE-REQ-{n + 1:06d}"
    )
    requirement_name = "Payment Services Regulatory Compliance"

    authority_type = PaymentProviderComplianceRecord.AuthorityType.REGULATOR
    authority_name = "Financial Services Regulatory Authority"
    jurisdiction = "NG"

    reference_number = factory.Sequence(
        lambda n: f"COMPLIANCE-REF-{n + 1:06d}"
    )
    certificate_number = ""

    issued_at = None
    effective_at = None
    expires_at = None
    last_reviewed_at = None
    next_review_at = None

    verification_status = (
        PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED
    )
    verified_at = None
    verified_by = None
    owner = None

    findings = factory.LazyFunction(list)
    remediation_plan = factory.LazyFunction(dict)
    evidence = factory.LazyFunction(list)
    metadata = factory.LazyFunction(dict)
    tags = factory.LazyFunction(
        lambda: ["compliance", "regulatory"]
    )

    source = "internal_compliance"
    external_id = factory.Sequence(
        lambda n: f"EXT-COMPLIANCE-{n + 1:06d}"
    )
    notes = ""

    @factory.lazy_attribute
    def next_review_at(self):
        return timezone.now() + timezone.timedelta(days=90)