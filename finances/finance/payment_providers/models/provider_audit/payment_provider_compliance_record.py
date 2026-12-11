import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderComplianceRecord(models.Model):
    """
    Records regulatory, legal, and policy compliance activities for a
    payment provider.

    Compliance records provide an auditable history of regulatory obligations,
    certifications, assessments, findings, remediation activities, and
    compliance evidence associated with a provider.

    Sensitive credentials, authentication secrets, private keys, cardholder
    data, and other restricted financial information must not be stored in
    compliance evidence or metadata. Evidence should contain references to
    securely managed documents or sanitized information rather than raw
    confidential content.
    """

    class RecordType(models.TextChoices):
        REGULATORY_REQUIREMENT = (
            "REGULATORY_REQUIREMENT",
            _("Regulatory requirement"),
        )
        CERTIFICATION = "CERTIFICATION", _("Certification")
        LICENSE = "LICENSE", _("License")
        AUDIT = "AUDIT", _("Audit")
        ASSESSMENT = "ASSESSMENT", _("Compliance assessment")
        POLICY = "POLICY", _("Policy")
        DATA_PROTECTION = "DATA_PROTECTION", _("Data protection")
        AML = "AML", _("Anti-money laundering")
        KYC = "KYC", _("Know your customer")
        PCI_DSS = "PCI_DSS", _("Payment Card Industry Data Security Standard")
        SECURITY = "SECURITY", _("Security compliance")
        TAX = "TAX", _("Tax compliance")
        REPORTING = "REPORTING", _("Regulatory reporting")
        OTHER = "OTHER", _("Other")

    class Status(models.TextChoices):
        DRAFT = "DRAFT", _("Draft")
        PENDING = "PENDING", _("Pending")
        UNDER_REVIEW = "UNDER_REVIEW", _("Under review")
        COMPLIANT = "COMPLIANT", _("Compliant")
        NON_COMPLIANT = "NON_COMPLIANT", _("Non-compliant")
        PARTIALLY_COMPLIANT = (
            "PARTIALLY_COMPLIANT",
            _("Partially compliant"),
        )
        REMEDIATION_REQUIRED = (
            "REMEDIATION_REQUIRED",
            _("Remediation required"),
        )
        REMEDIATION_IN_PROGRESS = (
            "REMEDIATION_IN_PROGRESS",
            _("Remediation in progress"),
        )
        EXPIRED = "EXPIRED", _("Expired")
        SUSPENDED = "SUSPENDED", _("Suspended")
        REVOKED = "REVOKED", _("Revoked")
        CLOSED = "CLOSED", _("Closed")

    class Severity(models.TextChoices):
        INFO = "INFO", _("Informational")
        LOW = "LOW", _("Low")
        MEDIUM = "MEDIUM", _("Medium")
        HIGH = "HIGH", _("High")
        CRITICAL = "CRITICAL", _("Critical")

    class AuthorityType(models.TextChoices):
        GOVERNMENT = "GOVERNMENT", _("Government authority")
        REGULATOR = "REGULATOR", _("Regulatory authority")
        CERTIFICATION_BODY = (
            "CERTIFICATION_BODY",
            _("Certification body"),
        )
        INDUSTRY_BODY = "INDUSTRY_BODY", _("Industry body")
        INTERNAL = "INTERNAL", _("Internal authority")
        THIRD_PARTY = "THIRD_PARTY", _("Third-party organization")
        OTHER = "OTHER", _("Other")

    class VerificationStatus(models.TextChoices):
        NOT_VERIFIED = "NOT_VERIFIED", _("Not verified")
        PENDING = "PENDING", _("Pending verification")
        VERIFIED = "VERIFIED", _("Verified")
        FAILED = "FAILED", _("Verification failed")
        EXPIRED = "EXPIRED", _("Verification expired")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="compliance_records",
        help_text=_("Payment provider associated with this compliance record."),
    )

    record_type = models.CharField(
        max_length=30,
        choices=RecordType.choices,
        db_index=True,
        help_text=_("Classification of the compliance record."),
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text=_("Current compliance status of the record."),
    )

    severity = models.CharField(
        max_length=10,
        choices=Severity.choices,
        default=Severity.INFO,
        db_index=True,
        help_text=_("Risk or impact severity associated with this record."),
    )

    title = models.CharField(
        max_length=255,
        help_text=_("Short descriptive title of the compliance record."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Detailed description of the compliance requirement or issue."),
    )

    requirement_code = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Reference code identifying the applicable regulatory or policy "
            "requirement."
        ),
    )

    requirement_name = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Name of the applicable regulatory or policy requirement."),
    )

    authority_type = models.CharField(
        max_length=20,
        choices=AuthorityType.choices,
        default=AuthorityType.OTHER,
        db_index=True,
        help_text=_("Type of authority responsible for the requirement."),
    )

    authority_name = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Name of the regulator, certification body, or authority."),
    )

    jurisdiction = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Country, region, or legal jurisdiction to which the record applies."
        ),
    )

    reference_number = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "External certification, license, audit, or compliance reference."
        ),
    )

    certificate_number = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_("Certificate or license number, when applicable."),
    )

    issued_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time the certificate, license, or approval was issued."),
    )

    effective_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time from which the compliance record is effective."),
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time when the compliance record expires."),
    )

    last_reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time the record was last reviewed."),
    )

    next_review_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Scheduled date and time for the next compliance review."),
    )

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.NOT_VERIFIED,
        db_index=True,
        help_text=_("Verification state of the compliance evidence."),
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time the compliance evidence was verified."),
    )

    verified_by = models.ForeignKey(
        "settings.AUTH_USER_MODEL",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_payment_provider_compliance_records",
        help_text=_("User who verified the compliance record, when applicable."),
    )

    owner = models.ForeignKey(
        "settings.AUTH_USER_MODEL",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_payment_provider_compliance_records",
        help_text=_("User responsible for maintaining this compliance record."),
    )

    findings = models.JSONField(
        default=list,
        blank=True,
        help_text=_(
            "Structured list of compliance findings. Do not include secrets "
            "or restricted financial information."
        ),
    )

    remediation_plan = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Structured remediation actions, responsibilities, and target "
            "dates for identified compliance gaps."
        ),
    )

    evidence = models.JSONField(
        default=list,
        blank=True,
        help_text=_(
            "References and metadata for securely stored compliance evidence. "
            "Do not store raw credentials or confidential document contents."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive compliance context and integration data."
        ),
    )

    tags = models.JSONField(
        default=list,
        blank=True,
        help_text=_("List of non-sensitive labels used to organize compliance records."),
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        help_text=_(
            "System, integration, or process that supplied the compliance record."
        ),
    )

    external_id = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_("Identifier of this record in an external compliance system."),
    )

    notes = models.TextField(
        blank=True,
        help_text=_("Internal non-sensitive notes about the compliance record."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Compliance Record")
        verbose_name_plural = _("Payment Provider Compliance Records")
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(
                fields=["payment_provider", "record_type", "status"],
                name="pp_comp_provider_type_idx",
            ),
            models.Index(
                fields=["payment_provider", "status", "expires_at"],
                name="pp_comp_provider_exp_idx",
            ),
            models.Index(
                fields=["payment_provider", "severity", "created_at"],
                name="pp_comp_provider_sev_idx",
            ),
            models.Index(
                fields=["payment_provider", "verification_status"],
                name="pp_comp_provider_ver_idx",
            ),
            models.Index(
                fields=["jurisdiction", "record_type"],
                name="pp_comp_juris_type_idx",
            ),
            models.Index(
                fields=["next_review_at", "status"],
                name="pp_comp_review_status_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    record_type__in=[
                        "REGULATORY_REQUIREMENT",
                        "CERTIFICATION",
                        "LICENSE",
                        "AUDIT",
                        "ASSESSMENT",
                        "POLICY",
                        "DATA_PROTECTION",
                        "AML",
                        "KYC",
                        "PCI_DSS",
                        "SECURITY",
                        "TAX",
                        "REPORTING",
                        "OTHER",
                    ]
                ),
                name="pp_comp_record_type_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=[
                        "DRAFT",
                        "PENDING",
                        "UNDER_REVIEW",
                        "COMPLIANT",
                        "NON_COMPLIANT",
                        "PARTIALLY_COMPLIANT",
                        "REMEDIATION_REQUIRED",
                        "REMEDIATION_IN_PROGRESS",
                        "EXPIRED",
                        "SUSPENDED",
                        "REVOKED",
                        "CLOSED",
                    ]
                ),
                name="pp_comp_status_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    severity__in=[
                        "INFO",
                        "LOW",
                        "MEDIUM",
                        "HIGH",
                        "CRITICAL",
                    ]
                ),
                name="pp_comp_severity_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    authority_type__in=[
                        "GOVERNMENT",
                        "REGULATOR",
                        "CERTIFICATION_BODY",
                        "INDUSTRY_BODY",
                        "INTERNAL",
                        "THIRD_PARTY",
                        "OTHER",
                    ]
                ),
                name="pp_comp_authority_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    verification_status__in=[
                        "NOT_VERIFIED",
                        "PENDING",
                        "VERIFIED",
                        "FAILED",
                        "EXPIRED",
                    ]
                ),
                name="pp_comp_verification_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(issued_at__isnull=True)
                    | Q(effective_at__isnull=True)
                    | Q(issued_at__lte=models.F("effective_at"))
                ),
                name="pp_comp_issued_effective_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_at__isnull=True)
                    | Q(expires_at__isnull=True)
                    | Q(effective_at__lte=models.F("expires_at"))
                ),
                name="pp_comp_effective_expiry_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(verified_at__isnull=True)
                    | Q(verification_status="VERIFIED")
                ),
                name="pp_comp_verified_at_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.title} - {self.payment_provider} "
            f"({self.get_status_display()})"
        )

    def clean(self):
        """
        Validate compliance classifications, date ranges, and structured data.
        """
        super().clean()

        errors = {}

        choice_fields = (
            ("record_type", self.RecordType.values),
            ("status", self.Status.values),
            ("severity", self.Severity.values),
            ("authority_type", self.AuthorityType.values),
            ("verification_status", self.VerificationStatus.values),
        )

        for field_name, allowed_values in choice_fields:
            value = getattr(self, field_name)

            if value not in allowed_values:
                errors[field_name] = _("Select a valid value.")

        if self.issued_at and self.effective_at:
            if self.issued_at > self.effective_at:
                errors["effective_at"] = _(
                    "Effective date cannot be earlier than the issue date."
                )

        if self.effective_at and self.expires_at:
            if self.effective_at > self.expires_at:
                errors["expires_at"] = _(
                    "Expiry date cannot be earlier than the effective date."
                )

        if self.verified_at and (
            self.verification_status != self.VerificationStatus.VERIFIED
        ):
            errors["verified_at"] = _(
                "A verification timestamp requires a verified status."
            )

        json_fields = (
            ("findings", list),
            ("remediation_plan", dict),
            ("evidence", list),
            ("metadata", dict),
            ("tags", list),
        )

        for field_name, expected_type in json_fields:
            if not isinstance(getattr(self, field_name), expected_type):
                errors[field_name] = _(
                    "This field must contain a valid JSON %(expected)s."
                ) % {
                    "expected": (
                        _("array") if expected_type is list else _("object")
                    )
                }

        text_fields = (
            "title",
            "requirement_code",
            "requirement_name",
            "authority_name",
            "jurisdiction",
            "reference_number",
            "certificate_number",
            "source",
            "external_id",
        )

        for field_name in text_fields:
            value = getattr(self, field_name)

            if value and value != value.strip():
                errors[field_name] = _(
                    "This field cannot contain leading or trailing whitespace."
                )

        if not self.title or not self.title.strip():
            errors["title"] = _("A compliance record title is required.")

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize textual identifiers before persistence.

        Full model validation is intentionally left to callers so that model
        persistence remains consistent with the project's service-layer
        validation approach.
        """
        for field_name in (
            "record_type",
            "status",
            "severity",
            "authority_type",
            "verification_status",
        ):
            value = getattr(self, field_name)

            if value:
                setattr(self, field_name, value.strip().upper())

        for field_name in (
            "title",
            "requirement_code",
            "requirement_name",
            "authority_name",
            "jurisdiction",
            "reference_number",
            "certificate_number",
            "source",
            "external_id",
        ):
            value = getattr(self, field_name)

            if value:
                setattr(self, field_name, value.strip())

        super().save(*args, **kwargs)