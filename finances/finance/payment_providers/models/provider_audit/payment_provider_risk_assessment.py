import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderRiskAssessment(models.Model):
    """
    Records risk assessments performed for payment providers.

    Risk assessments capture operational, financial, regulatory, security,
    technical, and third-party risks associated with a payment provider.
    They provide an auditable record of identified risks, assessment
    methodology, risk scores, findings, mitigation actions, and review
    decisions.

    Sensitive credentials, private keys, cardholder data, authentication
    secrets, and other restricted financial information must not be stored
    in assessment findings, evidence, metadata, or mitigation plans.
    Store references to securely managed evidence instead.
    """

    class AssessmentType(models.TextChoices):
        INITIAL = "INITIAL", _("Initial assessment")
        PERIODIC = "PERIODIC", _("Periodic assessment")
        CONTINUOUS = "CONTINUOUS", _("Continuous assessment")
        SECURITY = "SECURITY", _("Security assessment")
        OPERATIONAL = "OPERATIONAL", _("Operational assessment")
        FINANCIAL = "FINANCIAL", _("Financial assessment")
        COMPLIANCE = "COMPLIANCE", _("Compliance assessment")
        TECHNICAL = "TECHNICAL", _("Technical assessment")
        INCIDENT = "INCIDENT", _("Incident-triggered assessment")
        CHANGE = "CHANGE", _("Change-triggered assessment")
        DUE_DILIGENCE = "DUE_DILIGENCE", _("Due diligence assessment")
        OTHER = "OTHER", _("Other")

    class Status(models.TextChoices):
        DRAFT = "DRAFT", _("Draft")
        PENDING = "PENDING", _("Pending")
        IN_PROGRESS = "IN_PROGRESS", _("In progress")
        UNDER_REVIEW = "UNDER_REVIEW", _("Under review")
        APPROVED = "APPROVED", _("Approved")
        REJECTED = "REJECTED", _("Rejected")
        COMPLETED = "COMPLETED", _("Completed")
        EXPIRED = "EXPIRED", _("Expired")
        CANCELLED = "CANCELLED", _("Cancelled")

    class RiskLevel(models.TextChoices):
        NOT_ASSESSED = "NOT_ASSESSED", _("Not assessed")
        LOW = "LOW", _("Low")
        MEDIUM = "MEDIUM", _("Medium")
        HIGH = "HIGH", _("High")
        CRITICAL = "CRITICAL", _("Critical")

    class RiskCategory(models.TextChoices):
        OPERATIONAL = "OPERATIONAL", _("Operational")
        FINANCIAL = "FINANCIAL", _("Financial")
        REGULATORY = "REGULATORY", _("Regulatory")
        COMPLIANCE = "COMPLIANCE", _("Compliance")
        SECURITY = "SECURITY", _("Security")
        DATA_PRIVACY = "DATA_PRIVACY", _("Data privacy")
        TECHNICAL = "TECHNICAL", _("Technical")
        AVAILABILITY = "AVAILABILITY", _("Availability")
        FRAUD = "FRAUD", _("Fraud")
        REPUTATIONAL = "REPUTATIONAL", _("Reputational")
        THIRD_PARTY = "THIRD_PARTY", _("Third-party")
        CONCENTRATION = "CONCENTRATION", _("Concentration")
        LEGAL = "LEGAL", _("Legal")
        OTHER = "OTHER", _("Other")

    class AssessmentMethod(models.TextChoices):
        MANUAL = "MANUAL", _("Manual assessment")
        AUTOMATED = "AUTOMATED", _("Automated assessment")
        QUESTIONNAIRE = "QUESTIONNAIRE", _("Questionnaire")
        DOCUMENT_REVIEW = "DOCUMENT_REVIEW", _("Document review")
        AUDIT = "AUDIT", _("Audit")
        HYBRID = "HYBRID", _("Hybrid assessment")
        OTHER = "OTHER", _("Other")

    class TreatmentStrategy(models.TextChoices):
        UNDECIDED = "UNDECIDED", _("Undecided")
        AVOID = "AVOID", _("Avoid")
        MITIGATE = "MITIGATE", _("Mitigate")
        TRANSFER = "TRANSFER", _("Transfer")
        ACCEPT = "ACCEPT", _("Accept")

    class ReviewDecision(models.TextChoices):
        PENDING = "PENDING", _("Pending")
        APPROVED = "APPROVED", _("Approved")
        REJECTED = "REJECTED", _("Rejected")
        REVISION_REQUIRED = "REVISION_REQUIRED", _("Revision required")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="risk_assessments",
        help_text=_("Payment provider associated with this risk assessment."),
    )

    compliance_record = models.ForeignKey(
        "payment_providers.PaymentProviderComplianceRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="risk_assessments",
        help_text=_(
            "Optional compliance record associated with this risk assessment."
        ),
    )

    assessment_type = models.CharField(
        max_length=30,
        choices=AssessmentType.choices,
        default=AssessmentType.INITIAL,
        db_index=True,
        help_text=_("Classification of the risk assessment."),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
        help_text=_("Current lifecycle status of the assessment."),
    )

    risk_category = models.CharField(
        max_length=30,
        choices=RiskCategory.choices,
        default=RiskCategory.OTHER,
        db_index=True,
        help_text=_("Primary risk category evaluated by this assessment."),
    )

    risk_level = models.CharField(
        max_length=20,
        choices=RiskLevel.choices,
        default=RiskLevel.NOT_ASSESSED,
        db_index=True,
        help_text=_("Overall risk level determined by the assessment."),
    )

    assessment_method = models.CharField(
        max_length=20,
        choices=AssessmentMethod.choices,
        default=AssessmentMethod.MANUAL,
        help_text=_("Method used to conduct the risk assessment."),
    )

    title = models.CharField(
        max_length=255,
        help_text=_("Short descriptive title of the risk assessment."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Scope, objectives, and description of the assessment."),
    )

    assessment_reference = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_("Unique business or internal reference for the assessment."),
    )

    external_id = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_("Identifier of the assessment in an external risk system."),
    )

    assessment_scope = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Structured description of the systems, services, processes, "
            "and activities included in the assessment."
        ),
    )

    assessment_criteria = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Criteria, standards, thresholds, and rules used to evaluate risk."
        ),
    )

    methodology = models.TextField(
        blank=True,
        help_text=_("Description of the methodology and scoring approach used."),
    )

    likelihood_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text=_("Likelihood score on the configured 1-to-5 scale."),
    )

    impact_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text=_("Impact score on the configured 1-to-5 scale."),
    )

    inherent_risk_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text=_(
            "Risk score before considering existing controls or mitigations."
        ),
    )

    residual_risk_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text=_("Risk score remaining after existing controls are considered."),
    )

    risk_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Overall calculated or assigned risk score."),
    )

    risk_factors = models.JSONField(
        default=list,
        blank=True,
        help_text=_(
            "Structured list of risk factors identified during the assessment."
        ),
    )

    control_assessment = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Structured evaluation of existing safeguards and control effectiveness."
        ),
    )

    findings = models.JSONField(
        default=list,
        blank=True,
        help_text=_(
            "Structured list of identified risks, weaknesses, and observations."
        ),
    )

    recommendations = models.JSONField(
        default=list,
        blank=True,
        help_text=_(
            "Recommended actions for reducing or managing identified risks."
        ),
    )

    mitigation_plan = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Structured mitigation actions, responsibilities, and target dates."
        ),
    )

    treatment_strategy = models.CharField(
        max_length=20,
        choices=TreatmentStrategy.choices,
        default=TreatmentStrategy.UNDECIDED,
        db_index=True,
        help_text=_("Selected strategy for treating the identified risk."),
    )

    evidence = models.JSONField(
        default=list,
        blank=True,
        help_text=_(
            "References and metadata for securely stored assessment evidence. "
            "Do not store confidential document contents or secrets."
        ),
    )

    assumptions = models.JSONField(
        default=list,
        blank=True,
        help_text=_("Assumptions and limitations relevant to the assessment."),
    )

    limitations = models.JSONField(
        default=list,
        blank=True,
        help_text=_("Known limitations affecting the assessment results."),
    )

    tags = models.JSONField(
        default=list,
        blank=True,
        help_text=_("List of non-sensitive labels used to organize assessments."),
    )

    owner = models.ForeignKey(
        "settings.AUTH_USER_MODEL",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_payment_provider_risk_assessments",
        help_text=_("User responsible for managing the risk assessment."),
    )

    assessed_by = models.ForeignKey(
        "settings.AUTH_USER_MODEL",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conducted_payment_provider_risk_assessments",
        help_text=_("User or assessor responsible for conducting the assessment."),
    )

    reviewed_by = models.ForeignKey(
        "settings.AUTH_USER_MODEL",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_payment_provider_risk_assessments",
        help_text=_("User responsible for reviewing the assessment."),
    )

    review_decision = models.CharField(
        max_length=20,
        choices=ReviewDecision.choices,
        default=ReviewDecision.PENDING,
        db_index=True,
        help_text=_("Decision recorded during the assessment review."),
    )

    review_notes = models.TextField(
        blank=True,
        help_text=_("Non-sensitive comments and observations from the reviewer."),
    )

    assessed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time when the assessment was conducted."),
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time when the assessment was reviewed."),
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time when the assessment was approved."),
    )

    effective_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time from which the assessment results apply."),
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time when the assessment expires."),
    )

    next_review_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Scheduled date and time for the next risk assessment review."),
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("System, integration, or process that supplied the assessment."),
    )

    version = models.PositiveIntegerField(
        default=1,
        help_text=_("Assessment revision number."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this risk assessment is active."),
    )

    is_sensitive = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_(
            "Whether this assessment contains information requiring restricted handling."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional non-sensitive assessment context and metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Risk Assessment")
        verbose_name_plural = _("Payment Provider Risk Assessments")
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(
                fields=["payment_provider", "assessment_type", "status"],
                name="pp_risk_provider_type_idx",
            ),
            models.Index(
                fields=["payment_provider", "risk_level", "created_at"],
                name="pp_risk_provider_level_idx",
            ),
            models.Index(
                fields=["payment_provider", "risk_category", "status"],
                name="pp_risk_provider_cat_idx",
            ),
            models.Index(
                fields=["payment_provider", "expires_at", "status"],
                name="pp_risk_provider_exp_idx",
            ),
            models.Index(
                fields=["payment_provider", "next_review_at", "status"],
                name="pp_risk_provider_rev_idx",
            ),
            models.Index(
                fields=["review_decision", "reviewed_at"],
                name="pp_risk_review_decision_idx",
            ),
            models.Index(
                fields=["risk_score", "risk_level"],
                name="pp_risk_score_level_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    assessment_type__in=[
                        "INITIAL",
                        "PERIODIC",
                        "CONTINUOUS",
                        "SECURITY",
                        "OPERATIONAL",
                        "FINANCIAL",
                        "COMPLIANCE",
                        "TECHNICAL",
                        "INCIDENT",
                        "CHANGE",
                        "DUE_DILIGENCE",
                        "OTHER",
                    ]
                ),
                name="pp_risk_assessment_type_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=[
                        "DRAFT",
                        "PENDING",
                        "IN_PROGRESS",
                        "UNDER_REVIEW",
                        "APPROVED",
                        "REJECTED",
                        "COMPLETED",
                        "EXPIRED",
                        "CANCELLED",
                    ]
                ),
                name="pp_risk_status_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    risk_category__in=[
                        "OPERATIONAL",
                        "FINANCIAL",
                        "REGULATORY",
                        "COMPLIANCE",
                        "SECURITY",
                        "DATA_PRIVACY",
                        "TECHNICAL",
                        "AVAILABILITY",
                        "FRAUD",
                        "REPUTATIONAL",
                        "THIRD_PARTY",
                        "CONCENTRATION",
                        "LEGAL",
                        "OTHER",
                    ]
                ),
                name="pp_risk_category_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    risk_level__in=[
                        "NOT_ASSESSED",
                        "LOW",
                        "MEDIUM",
                        "HIGH",
                        "CRITICAL",
                    ]
                ),
                name="pp_risk_level_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    assessment_method__in=[
                        "MANUAL",
                        "AUTOMATED",
                        "QUESTIONNAIRE",
                        "DOCUMENT_REVIEW",
                        "AUDIT",
                        "HYBRID",
                        "OTHER",
                    ]
                ),
                name="pp_risk_method_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    treatment_strategy__in=[
                        "UNDECIDED",
                        "AVOID",
                        "MITIGATE",
                        "TRANSFER",
                        "ACCEPT",
                    ]
                ),
                name="pp_risk_treatment_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    review_decision__in=[
                        "PENDING",
                        "APPROVED",
                        "REJECTED",
                        "REVISION_REQUIRED",
                    ]
                ),
                name="pp_risk_review_decision_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(likelihood_score__isnull=True)
                    | Q(likelihood_score__gte=1, likelihood_score__lte=5)
                ),
                name="pp_risk_likelihood_range_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(impact_score__isnull=True)
                    | Q(impact_score__gte=1, impact_score__lte=5)
                ),
                name="pp_risk_impact_range_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(inherent_risk_score__isnull=True)
                    | Q(inherent_risk_score__lte=25)
                ),
                name="pp_risk_inherent_score_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(residual_risk_score__isnull=True)
                    | Q(residual_risk_score__lte=25)
                ),
                name="pp_risk_residual_score_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(risk_score__isnull=True)
                    | Q(risk_score__lte=25)
                ),
                name="pp_risk_score_valid",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1),
                name="pp_risk_version_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_at__isnull=True)
                    | Q(expires_at__isnull=True)
                    | Q(effective_at__lte=models.F("expires_at"))
                ),
                name="pp_risk_effective_expiry_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(assessed_at__isnull=True)
                    | Q(reviewed_at__isnull=True)
                    | Q(assessed_at__lte=models.F("reviewed_at"))
                ),
                name="pp_risk_assessed_reviewed_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(reviewed_at__isnull=True)
                    | Q(approved_at__isnull=True)
                    | Q(reviewed_at__lte=models.F("approved_at"))
                ),
                name="pp_risk_review_approved_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(approved_at__isnull=True)
                    | Q(review_decision="APPROVED")
                ),
                name="pp_risk_approved_at_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.title} - {self.payment_provider} "
            f"({self.get_risk_level_display()})"
        )

    def clean(self):
        """
        Validate assessment classifications, scores, dates, and structured data.
        """
        super().clean()

        errors = {}

        choice_fields = (
            ("assessment_type", self.AssessmentType.values),
            ("status", self.Status.values),
            ("risk_category", self.RiskCategory.values),
            ("risk_level", self.RiskLevel.values),
            ("assessment_method", self.AssessmentMethod.values),
            ("treatment_strategy", self.TreatmentStrategy.values),
            ("review_decision", self.ReviewDecision.values),
        )

        for field_name, allowed_values in choice_fields:
            if getattr(self, field_name) not in allowed_values:
                errors[field_name] = _("Select a valid value.")

        score_fields = (
            "likelihood_score",
            "impact_score",
        )

        for field_name in score_fields:
            value = getattr(self, field_name)

            if value is not None and not 1 <= value <= 5:
                errors[field_name] = _(
                    "This score must be between 1 and 5."
                )

        aggregate_score_fields = (
            "inherent_risk_score",
            "residual_risk_score",
            "risk_score",
        )

        for field_name in aggregate_score_fields:
            value = getattr(self, field_name)

            if value is not None and value > 25:
                errors[field_name] = _(
                    "This score cannot exceed 25."
                )

        if self.likelihood_score is not None and self.impact_score is not None:
            calculated_score = self.likelihood_score * self.impact_score

            if (
                self.inherent_risk_score is not None
                and self.inherent_risk_score != calculated_score
            ):
                errors["inherent_risk_score"] = _(
                    "The inherent risk score must match likelihood multiplied by impact."
                )

        if self.effective_at and self.expires_at:
            if self.effective_at > self.expires_at:
                errors["expires_at"] = _(
                    "Expiry date cannot be earlier than the effective date."
                )

        if self.assessed_at and self.reviewed_at:
            if self.assessed_at > self.reviewed_at:
                errors["reviewed_at"] = _(
                    "Review date cannot be earlier than the assessment date."
                )

        if self.reviewed_at and self.approved_at:
            if self.reviewed_at > self.approved_at:
                errors["approved_at"] = _(
                    "Approval date cannot be earlier than the review date."
                )

        if self.approved_at and (
            self.review_decision != self.ReviewDecision.APPROVED
        ):
            errors["approved_at"] = _(
                "An approval timestamp requires an approved review decision."
            )

        if (
            self.review_decision == self.ReviewDecision.APPROVED
            and self.approved_at is None
        ):
            errors["approved_at"] = _(
                "An approved assessment requires an approval timestamp."
            )

        if self.status == self.Status.APPROVED:
            if self.review_decision != self.ReviewDecision.APPROVED:
                errors["review_decision"] = _(
                    "An approved assessment requires an approved review decision."
                )

            if self.approved_at is None:
                errors["approved_at"] = _(
                    "An approved assessment requires an approval timestamp."
                )

        json_fields = (
            ("assessment_scope", dict),
            ("assessment_criteria", dict),
            ("risk_factors", list),
            ("control_assessment", dict),
            ("findings", list),
            ("recommendations", list),
            ("mitigation_plan", dict),
            ("evidence", list),
            ("assumptions", list),
            ("limitations", list),
            ("tags", list),
            ("metadata", dict),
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
            "assessment_reference",
            "external_id",
            "source",
        )

        for field_name in text_fields:
            value = getattr(self, field_name)

            if value and value != value.strip():
                errors[field_name] = _(
                    "This field cannot contain leading or trailing whitespace."
                )

        if not self.title or not self.title.strip():
            errors["title"] = _("An assessment title is required.")

        if self.version < 1:
            errors["version"] = _("Assessment version must be at least 1.")

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize assessment classifications and textual identifiers.

        Full model validation is intentionally left to callers so persistence
        remains consistent with the project's service-layer validation approach.
        """
        for field_name in (
            "assessment_type",
            "status",
            "risk_category",
            "risk_level",
            "assessment_method",
            "treatment_strategy",
            "review_decision",
        ):
            value = getattr(self, field_name)

            if value:
                setattr(self, field_name, value.strip().upper())

        for field_name in (
            "title",
            "assessment_reference",
            "external_id",
            "source",
        ):
            value = getattr(self, field_name)

            if value:
                setattr(self, field_name, value.strip())

        super().save(*args, **kwargs)

    @property
    def is_completed(self):
        return self.status in {
            self.Status.APPROVED,
            self.Status.REJECTED,
            self.Status.COMPLETED,
            self.Status.EXPIRED,
            self.Status.CANCELLED,
        }

    @property
    def is_approved(self):
        return (
            self.status == self.Status.APPROVED
            and self.review_decision == self.ReviewDecision.APPROVED
        )

    @property
    def requires_attention(self):
        return self.risk_level in {
            self.RiskLevel.HIGH,
            self.RiskLevel.CRITICAL,
        } or self.status in {
            self.Status.PENDING,
            self.Status.UNDER_REVIEW,
            self.Status.REJECTED,
        }

    @property
    def is_expired(self):
        return (
            self.expires_at is not None
            and self.expires_at <= timezone.now()
        )

    @property
    def is_overdue_for_review(self):
        return (
            self.next_review_at is not None
            and self.next_review_at <= timezone.now()
        )

    @property
    def risk_score_label(self):
        if self.risk_score is None:
            return self.get_risk_level_display()

        return f"{self.risk_score}/25 ({self.get_risk_level_display()})"