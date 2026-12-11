import factory
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_audit.payment_provider_risk_assessment import (
    PaymentProviderRiskAssessment,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderRiskAssessmentFactory(DjangoModelFactory):
    """Factory for creating payment provider risk assessments."""

    class Meta:
        model = PaymentProviderRiskAssessment

    payment_provider = factory.SubFactory(PaymentProviderFactory)

    assessment_type = PaymentProviderRiskAssessment.AssessmentType.INITIAL
    status = PaymentProviderRiskAssessment.Status.DRAFT
    risk_category = PaymentProviderRiskAssessment.RiskCategory.OTHER
    risk_level = PaymentProviderRiskAssessment.RiskLevel.NOT_ASSESSED
    assessment_method = PaymentProviderRiskAssessment.AssessmentMethod.MANUAL

    title = factory.Sequence(
        lambda n: f"Payment Provider Risk Assessment {n}"
    )
    description = factory.Faker("paragraph")
    assessment_reference = factory.Sequence(
        lambda n: f"RISK-ASSESSMENT-{n:06d}"
    )
    external_id = factory.Sequence(
        lambda n: f"EXT-RISK-{n:06d}"
    )

    assessment_scope = factory.LazyFunction(
        lambda: {
            "services": ["payment processing", "refund processing"],
            "systems": ["payment API", "webhook infrastructure"],
            "environment": "production",
        }
    )
    assessment_criteria = factory.LazyFunction(
        lambda: {
            "framework": "internal-risk-framework",
            "scoring_scale": "1-5",
            "review_required": True,
        }
    )
    methodology = factory.Faker("paragraph")

    likelihood_score = None
    impact_score = None
    inherent_risk_score = None
    residual_risk_score = None
    risk_score = None

    risk_factors = factory.LazyFunction(
        lambda: [
            {
                "category": "availability",
                "description": "Potential service interruption",
                "severity": "medium",
            }
        ]
    )
    control_assessment = factory.LazyFunction(
        lambda: {
            "monitoring": {
                "implemented": True,
                "effectiveness": "adequate",
            },
            "access_control": {
                "implemented": True,
                "effectiveness": "adequate",
            },
        }
    )
    findings = factory.LazyFunction(
        lambda: [
            {
                "reference": "FINDING-001",
                "description": "Monitoring controls require periodic review.",
                "severity": "medium",
            }
        ]
    )
    recommendations = factory.LazyFunction(
        lambda: [
            {
                "reference": "REC-001",
                "action": "Review monitoring controls periodically.",
                "priority": "medium",
            }
        ]
    )
    mitigation_plan = factory.LazyFunction(
        lambda: {
            "actions": [
                {
                    "reference": "ACTION-001",
                    "description": "Review monitoring configuration.",
                    "status": "pending",
                }
            ]
        }
    )
    treatment_strategy = (
        PaymentProviderRiskAssessment.TreatmentStrategy.UNDECIDED
    )
    evidence = factory.LazyFunction(
        lambda: [
            {
                "reference": "EVIDENCE-001",
                "type": "audit_report",
                "storage_reference": "secure-storage/evidence-001",
            }
        ]
    )
    assumptions = factory.LazyFunction(
        lambda: ["Provider documentation is current."]
    )
    limitations = factory.LazyFunction(
        lambda: ["Assessment is based on information available at review time."]
    )
    tags = factory.LazyFunction(
        lambda: ["payment-provider", "risk-assessment"]
    )

    review_decision = PaymentProviderRiskAssessment.ReviewDecision.PENDING
    review_notes = ""

    assessed_at = None
    reviewed_at = None
    approved_at = None
    effective_at = None
    expires_at = None
    next_review_at = None

    source = "internal-risk-management"
    version = 1
    is_active = True
    is_sensitive = False
    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "assessment_context": {
                "environment": "production",
                "automated": False,
            },
        }
    )

    class Params:
        low_risk = factory.Trait(
            risk_category=PaymentProviderRiskAssessment.RiskCategory.OPERATIONAL,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.LOW,
            likelihood_score=1,
            impact_score=2,
            inherent_risk_score=2,
            residual_risk_score=1,
            risk_score=1,
            treatment_strategy=PaymentProviderRiskAssessment.TreatmentStrategy.ACCEPT,
        )

        medium_risk = factory.Trait(
            risk_category=PaymentProviderRiskAssessment.RiskCategory.FINANCIAL,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.MEDIUM,
            likelihood_score=3,
            impact_score=3,
            inherent_risk_score=9,
            residual_risk_score=6,
            risk_score=6,
            treatment_strategy=PaymentProviderRiskAssessment.TreatmentStrategy.MITIGATE,
        )

        high_risk = factory.Trait(
            risk_category=PaymentProviderRiskAssessment.RiskCategory.SECURITY,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.HIGH,
            likelihood_score=4,
            impact_score=4,
            inherent_risk_score=16,
            residual_risk_score=12,
            risk_score=12,
            treatment_strategy=PaymentProviderRiskAssessment.TreatmentStrategy.MITIGATE,
        )

        critical_risk = factory.Trait(
            risk_category=PaymentProviderRiskAssessment.RiskCategory.FRAUD,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.CRITICAL,
            likelihood_score=5,
            impact_score=5,
            inherent_risk_score=25,
            residual_risk_score=20,
            risk_score=20,
            treatment_strategy=PaymentProviderRiskAssessment.TreatmentStrategy.AVOID,
            is_sensitive=True,
        )

        security_assessment = factory.Trait(
            assessment_type=PaymentProviderRiskAssessment.AssessmentType.SECURITY,
            risk_category=PaymentProviderRiskAssessment.RiskCategory.SECURITY,
            assessment_method=PaymentProviderRiskAssessment.AssessmentMethod.AUDIT,
        )

        periodic_assessment = factory.Trait(
            assessment_type=PaymentProviderRiskAssessment.AssessmentType.PERIODIC,
        )

        automated_assessment = factory.Trait(
            assessment_type=PaymentProviderRiskAssessment.AssessmentType.CONTINUOUS,
            assessment_method=PaymentProviderRiskAssessment.AssessmentMethod.AUTOMATED,
        )

        pending = factory.Trait(
            status=PaymentProviderRiskAssessment.Status.PENDING,
        )

        in_progress = factory.Trait(
            status=PaymentProviderRiskAssessment.Status.IN_PROGRESS,
        )

        under_review = factory.Trait(
            status=PaymentProviderRiskAssessment.Status.UNDER_REVIEW,
        )

        rejected = factory.Trait(
            status=PaymentProviderRiskAssessment.Status.REJECTED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.REJECTED,
        )

        completed = factory.Trait(
            status=PaymentProviderRiskAssessment.Status.COMPLETED,
        )

        expired = factory.Trait(
            status=PaymentProviderRiskAssessment.Status.EXPIRED,
        )

        cancelled = factory.Trait(
            status=PaymentProviderRiskAssessment.Status.CANCELLED,
        )

        approved = factory.Trait(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
            assessed_at=factory.LazyFunction(
                lambda: __import__(
                    "django.utils.timezone",
                    fromlist=["now"],
                ).now()
            ),
            reviewed_at=factory.LazyFunction(
                lambda: __import__(
                    "django.utils.timezone",
                    fromlist=["now"],
                ).now()
            ),
            approved_at=factory.LazyFunction(
                lambda: __import__(
                    "django.utils.timezone",
                    fromlist=["now"],
                ).now()
            ),
        )

        overdue_review = factory.Trait(
            next_review_at=factory.LazyFunction(
                lambda: __import__(
                    "django.utils.timezone",
                    fromlist=["now"],
                ).now() - __import__(
                    "datetime",
                    fromlist=["timedelta"],
                ).timedelta(days=7)
            ),
        )

        expired_assessment = factory.Trait(
            expires_at=factory.LazyFunction(
                lambda: __import__(
                    "django.utils.timezone",
                    fromlist=["now"],
                ).now() - __import__(
                    "datetime",
                    fromlist=["timedelta"],
                ).timedelta(days=1)
            ),
        )

        inactive = factory.Trait(
            is_active=False,
        )

        sensitive = factory.Trait(
            is_sensitive=True,
        )

        with_scores = factory.Trait(
            likelihood_score=3,
            impact_score=4,
            inherent_risk_score=12,
            residual_risk_score=8,
            risk_score=8,
            risk_level=PaymentProviderRiskAssessment.RiskLevel.MEDIUM,
        )

        with_comprehensive_findings = factory.Trait(
            risk_factors=factory.LazyFunction(
                lambda: [
                    {
                        "category": "security",
                        "description": "Access control weakness",
                        "severity": "high",
                    },
                    {
                        "category": "availability",
                        "description": "Potential service disruption",
                        "severity": "medium",
                    },
                ]
            ),
            findings=factory.LazyFunction(
                lambda: [
                    {
                        "reference": "FINDING-001",
                        "description": "Access control review required.",
                        "severity": "high",
                        "status": "open",
                    },
                    {
                        "reference": "FINDING-002",
                        "description": "Availability monitoring needs improvement.",
                        "severity": "medium",
                        "status": "open",
                    },
                ]
            ),
            recommendations=factory.LazyFunction(
                lambda: [
                    {
                        "reference": "REC-001",
                        "action": "Strengthen access control reviews.",
                        "priority": "high",
                    },
                    {
                        "reference": "REC-002",
                        "action": "Improve availability monitoring.",
                        "priority": "medium",
                    },
                ]
            ),
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "factory",
                    "assessment_context": {
                        "environment": "test",
                        "review_required": True,
                    },
                }
            ),
        )