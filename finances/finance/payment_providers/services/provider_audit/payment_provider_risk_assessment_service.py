from typing import Any, Iterable, Optional
from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_risk_assessment import (
    PaymentProviderRiskAssessment,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_risk_assessment_selector import (
    count_payment_provider_risk_assessments,
    filter_payment_provider_risk_assessments,
    get_active_payment_provider_risk_assessments,
    get_approved_payment_provider_risk_assessments,
    get_expired_payment_provider_risk_assessments,
    get_inactive_payment_provider_risk_assessments,
    get_overdue_payment_provider_risk_assessments,
    get_payment_provider_risk_assessment_by_external_id,
    get_payment_provider_risk_assessment_by_id,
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


PaymentProviderRiskAssessmentModel = PaymentProviderRiskAssessment

PAYMENT_PROVIDER_RISK_ASSESSMENT_MUTABLE_FIELDS = frozenset(
    {
        "payment_provider",
        "payment_provider_id",
        "compliance_record",
        "compliance_record_id",
        "assessment_type",
        "status",
        "risk_category",
        "risk_level",
        "assessment_method",
        "title",
        "description",
        "assessment_reference",
        "external_id",
        "assessment_scope",
        "assessment_criteria",
        "methodology",
        "likelihood_score",
        "impact_score",
        "inherent_risk_score",
        "residual_risk_score",
        "risk_score",
        "risk_factors",
        "control_assessment",
        "findings",
        "recommendations",
        "mitigation_plan",
        "treatment_strategy",
        "evidence",
        "assumptions",
        "limitations",
        "tags",
        "owner",
        "owner_id",
        "assessed_by",
        "assessed_by_id",
        "reviewed_by",
        "reviewed_by_id",
        "review_decision",
        "review_notes",
        "assessed_at",
        "reviewed_at",
        "approved_at",
        "effective_at",
        "expires_at",
        "next_review_at",
        "source",
        "version",
        "is_active",
        "is_sensitive",
        "metadata",
    }
)

PAYMENT_PROVIDER_RISK_ASSESSMENT_TERMINAL_STATUSES = frozenset(
    {
        PaymentProviderRiskAssessment.Status.APPROVED,
        PaymentProviderRiskAssessment.Status.REJECTED,
        PaymentProviderRiskAssessment.Status.COMPLETED,
        PaymentProviderRiskAssessment.Status.EXPIRED,
        PaymentProviderRiskAssessment.Status.CANCELLED,
    }
)

PAYMENT_PROVIDER_RISK_ASSESSMENT_REVIEWABLE_STATUSES = frozenset(
    {
        PaymentProviderRiskAssessment.Status.IN_PROGRESS,
        PaymentProviderRiskAssessment.Status.UNDER_REVIEW,
    }
)


def _validate_assessment_data(data: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a dictionary of assessment fields."""
    if not isinstance(data, dict):
        raise ValidationError("Assessment data must be a dictionary.")

    validated_data = dict(data)
    unknown_fields = set(validated_data) - PAYMENT_PROVIDER_RISK_ASSESSMENT_MUTABLE_FIELDS

    if unknown_fields:
        raise ValidationError(
            {
                field: "This field is not supported or cannot be modified."
                for field in sorted(unknown_fields)
            }
        )

    return validated_data


def _validate_metadata(metadata: Any) -> dict:
    if not isinstance(metadata, dict):
        raise ValidationError({"metadata": "Metadata must be a dictionary."})
    return metadata


def _get_assessment_or_raise(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
    for_update: bool = False,
) -> PaymentProviderRiskAssessment:
    """Retrieve an assessment or raise a validation error."""
    if for_update:
        queryset = get_payment_provider_risk_assessment_queryset().select_for_update()
        queryset = queryset.filter(id=assessment_id)

        if payment_provider_id is not None:
            queryset = queryset.filter(
                payment_provider_id=payment_provider_id
            )

        assessment = queryset.first()
    elif payment_provider_id is not None:
        assessment = get_payment_provider_risk_assessment_by_provider_and_id(
            payment_provider_id,
            assessment_id,
        )
    else:
        assessment = get_payment_provider_risk_assessment_by_id(assessment_id)

    if assessment is None:
        raise ValidationError(
            {"assessment": "The requested payment provider risk assessment does not exist."}
        )

    return assessment


def _ensure_not_terminal(
    assessment: PaymentProviderRiskAssessment,
) -> None:
    if assessment.status in PAYMENT_PROVIDER_RISK_ASSESSMENT_TERMINAL_STATUSES:
        raise ValidationError(
            {"status": "A completed assessment cannot undergo this operation."}
        )


def _save_assessment(
    assessment: PaymentProviderRiskAssessment,
    *,
    update_fields: Optional[Iterable[str]] = None,
) -> PaymentProviderRiskAssessment:
    """Run model validation before persisting an assessment."""
    assessment.full_clean()

    if update_fields is None:
        assessment.save()
    else:
        fields = set(update_fields)
        fields.add("updated_at")
        assessment.save(update_fields=fields)

    return assessment


@transaction.atomic
def create_payment_provider_risk_assessment(
    data: dict[str, Any],
) -> PaymentProviderRiskAssessment:
    """Create and validate a payment provider risk assessment."""
    validated_data = _validate_assessment_data(data)

    assessment = PaymentProviderRiskAssessment(**validated_data)
    assessment.full_clean()
    assessment.save()

    return assessment


@transaction.atomic
def update_payment_provider_risk_assessment(
    assessment_id: UUID,
    data: dict[str, Any],
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Update an existing assessment after validating its mutable fields."""
    validated_data = _validate_assessment_data(data)

    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.status in PAYMENT_PROVIDER_RISK_ASSESSMENT_TERMINAL_STATUSES:
        raise ValidationError(
            {"status": "A completed assessment cannot be modified."}
        )

    for field_name, value in validated_data.items():
        setattr(assessment, field_name, value)

    return _save_assessment(assessment)


@transaction.atomic
def delete_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> bool:
    """Delete an assessment that has not entered a terminal lifecycle state."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.status in PAYMENT_PROVIDER_RISK_ASSESSMENT_TERMINAL_STATUSES:
        raise ValidationError(
            {"status": "Completed assessments cannot be deleted."}
        )

    assessment.delete()
    return True


def validate_payment_provider_risk_assessment_data(
    data: dict[str, Any],
    *,
    assessment_id: Optional[UUID] = None,
) -> bool:
    """Validate assessment data without persisting changes."""
    validated_data = _validate_assessment_data(data)

    if assessment_id is not None:
        assessment = get_payment_provider_risk_assessment_by_id(assessment_id)

        if assessment is None:
            raise ValidationError(
                {"assessment": "The requested assessment does not exist."}
            )
    else:
        assessment = PaymentProviderRiskAssessment()

    for field_name, value in validated_data.items():
        setattr(assessment, field_name, value)

    assessment.full_clean()
    return True


def get_payment_provider_risk_assessment_service_data(
    assessment: PaymentProviderRiskAssessment,
    *,
    include_sensitive: bool = False,
) -> dict[str, Any]:
    """
    Return a normalized assessment representation.

    Sensitive assessments omit detailed evidence and structured findings unless
    the caller explicitly has a reason to request the sensitive representation.
    """
    if not isinstance(assessment, PaymentProviderRiskAssessment):
        raise ValidationError("A valid risk assessment instance is required.")

    data = {
        "id": str(assessment.id),
        "payment_provider_id": assessment.payment_provider_id,
        "compliance_record_id": assessment.compliance_record_id,
        "assessment_type": assessment.assessment_type,
        "status": assessment.status,
        "risk_category": assessment.risk_category,
        "risk_level": assessment.risk_level,
        "assessment_method": assessment.assessment_method,
        "title": assessment.title,
        "description": assessment.description,
        "assessment_reference": assessment.assessment_reference,
        "external_id": assessment.external_id,
        "likelihood_score": assessment.likelihood_score,
        "impact_score": assessment.impact_score,
        "inherent_risk_score": assessment.inherent_risk_score,
        "residual_risk_score": assessment.residual_risk_score,
        "risk_score": assessment.risk_score,
        "risk_score_label": assessment.risk_score_label,
        "treatment_strategy": assessment.treatment_strategy,
        "owner_id": assessment.owner_id,
        "assessed_by_id": assessment.assessed_by_id,
        "reviewed_by_id": assessment.reviewed_by_id,
        "review_decision": assessment.review_decision,
        "review_notes": assessment.review_notes,
        "assessed_at": assessment.assessed_at,
        "reviewed_at": assessment.reviewed_at,
        "approved_at": assessment.approved_at,
        "effective_at": assessment.effective_at,
        "expires_at": assessment.expires_at,
        "next_review_at": assessment.next_review_at,
        "source": assessment.source,
        "version": assessment.version,
        "is_active": assessment.is_active,
        "is_sensitive": assessment.is_sensitive,
        "is_completed": assessment.is_completed,
        "is_approved": assessment.is_approved,
        "requires_attention": assessment.requires_attention,
        "is_expired": assessment.is_expired,
        "is_overdue_for_review": assessment.is_overdue_for_review,
        "created_at": assessment.created_at,
        "updated_at": assessment.updated_at,
    }

    if include_sensitive or not assessment.is_sensitive:
        data.update(
            {
                "assessment_scope": assessment.assessment_scope,
                "assessment_criteria": assessment.assessment_criteria,
                "methodology": assessment.methodology,
                "risk_factors": assessment.risk_factors,
                "control_assessment": assessment.control_assessment,
                "findings": assessment.findings,
                "recommendations": assessment.recommendations,
                "mitigation_plan": assessment.mitigation_plan,
                "evidence": assessment.evidence,
                "assumptions": assessment.assumptions,
                "limitations": assessment.limitations,
                "tags": assessment.tags,
                "metadata": assessment.metadata,
            }
        )

    return data


def get_payment_provider_risk_assessment_or_raise(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Retrieve an assessment or raise when it does not exist."""
    return _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
    )


def get_payment_provider_risk_assessment_service_data_by_id(
    assessment_id: UUID,
    *,
    include_sensitive: bool = False,
) -> dict[str, Any]:
    assessment = get_payment_provider_risk_assessment_or_raise(assessment_id)
    return get_payment_provider_risk_assessment_service_data(
        assessment,
        include_sensitive=include_sensitive,
    )


@transaction.atomic
def submit_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Submit a draft assessment for processing."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.status != PaymentProviderRiskAssessment.Status.DRAFT:
        raise ValidationError(
            {"status": "Only draft assessments can be submitted."}
        )

    assessment.status = PaymentProviderRiskAssessment.Status.PENDING
    return _save_assessment(assessment, update_fields={"status"})


@transaction.atomic
def start_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    assessed_by=None,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Move a pending assessment into the in-progress state."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.status != PaymentProviderRiskAssessment.Status.PENDING:
        raise ValidationError(
            {"status": "Only pending assessments can be started."}
        )

    assessment.status = PaymentProviderRiskAssessment.Status.IN_PROGRESS

    if assessed_by is not None:
        assessment.assessed_by = assessed_by

    if assessment.assessed_at is None:
        assessment.assessed_at = timezone.now()

    return _save_assessment(
        assessment,
        update_fields={"status", "assessed_by", "assessed_at"},
    )


@transaction.atomic
def submit_payment_provider_risk_assessment_for_review(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Submit an in-progress assessment for review."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.status != PaymentProviderRiskAssessment.Status.IN_PROGRESS:
        raise ValidationError(
            {"status": "Only in-progress assessments can be submitted for review."}
        )

    assessment.status = PaymentProviderRiskAssessment.Status.UNDER_REVIEW

    if assessment.assessed_at is None:
        assessment.assessed_at = timezone.now()

    return _save_assessment(
        assessment,
        update_fields={"status", "assessed_at"},
    )


@transaction.atomic
def record_payment_provider_risk_assessment_review(
    assessment_id: UUID,
    *,
    decision: str,
    reviewed_by=None,
    review_notes: Optional[str] = None,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Record a review decision and update the assessment lifecycle."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.status not in PAYMENT_PROVIDER_RISK_ASSESSMENT_REVIEWABLE_STATUSES:
        raise ValidationError(
            {"status": "Only in-progress or under-review assessments can be reviewed."}
        )

    if not isinstance(decision, str):
        raise ValidationError({"decision": "A valid review decision is required."})

    decision = decision.strip().upper()

    if decision not in PaymentProviderRiskAssessment.ReviewDecision.values:
        raise ValidationError({"decision": "Select a valid review decision."})

    if decision == PaymentProviderRiskAssessment.ReviewDecision.PENDING:
        raise ValidationError(
            {"decision": "A review must record a final decision or request revision."}
        )

    assessment.review_decision = decision
    assessment.reviewed_at = timezone.now()

    if reviewed_by is not None:
        assessment.reviewed_by = reviewed_by

    if review_notes is not None:
        if not isinstance(review_notes, str):
            raise ValidationError(
                {"review_notes": "Review notes must be a string."}
            )
        assessment.review_notes = review_notes.strip()

    if decision == PaymentProviderRiskAssessment.ReviewDecision.APPROVED:
        assessment.status = PaymentProviderRiskAssessment.Status.APPROVED
        assessment.approved_at = timezone.now()
    elif decision == PaymentProviderRiskAssessment.ReviewDecision.REJECTED:
        assessment.status = PaymentProviderRiskAssessment.Status.REJECTED
        assessment.approved_at = None
    else:
        assessment.status = PaymentProviderRiskAssessment.Status.IN_PROGRESS
        assessment.approved_at = None

    return _save_assessment(
        assessment,
        update_fields={
            "review_decision",
            "reviewed_at",
            "reviewed_by",
            "review_notes",
            "status",
            "approved_at",
        },
    )


@transaction.atomic
def approve_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    reviewed_by=None,
    review_notes: Optional[str] = None,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Approve an assessment by recording an approved review decision."""
    return record_payment_provider_risk_assessment_review(
        assessment_id,
        decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
        reviewed_by=reviewed_by,
        review_notes=review_notes,
        payment_provider_id=payment_provider_id,
    )


@transaction.atomic
def reject_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    reviewed_by=None,
    review_notes: Optional[str] = None,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Reject an assessment by recording a rejected review decision."""
    return record_payment_provider_risk_assessment_review(
        assessment_id,
        decision=PaymentProviderRiskAssessment.ReviewDecision.REJECTED,
        reviewed_by=reviewed_by,
        review_notes=review_notes,
        payment_provider_id=payment_provider_id,
    )


@transaction.atomic
def request_payment_provider_risk_assessment_revision(
    assessment_id: UUID,
    *,
    reviewed_by=None,
    review_notes: Optional[str] = None,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Return an assessment to the in-progress state for revision."""
    return record_payment_provider_risk_assessment_review(
        assessment_id,
        decision=PaymentProviderRiskAssessment.ReviewDecision.REVISION_REQUIRED,
        reviewed_by=reviewed_by,
        review_notes=review_notes,
        payment_provider_id=payment_provider_id,
    )


@transaction.atomic
def complete_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Mark an in-progress assessment as completed without approving it."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.status != PaymentProviderRiskAssessment.Status.IN_PROGRESS:
        raise ValidationError(
            {"status": "Only in-progress assessments can be completed."}
        )

    assessment.status = PaymentProviderRiskAssessment.Status.COMPLETED
    return _save_assessment(assessment, update_fields={"status"})


@transaction.atomic
def expire_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Mark an assessment as expired when its expiry date has passed."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.expires_at is None or assessment.expires_at > timezone.now():
        raise ValidationError(
            {"expires_at": "The assessment has not reached its expiry date."}
        )

    if assessment.status in PAYMENT_PROVIDER_RISK_ASSESSMENT_TERMINAL_STATUSES:
        if assessment.status == PaymentProviderRiskAssessment.Status.EXPIRED:
            return assessment
        raise ValidationError(
            {"status": "This assessment is already in a terminal state."}
        )

    assessment.status = PaymentProviderRiskAssessment.Status.EXPIRED
    return _save_assessment(assessment, update_fields={"status"})


@transaction.atomic
def cancel_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Cancel an assessment that has not reached a terminal state."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.status = PaymentProviderRiskAssessment.Status.CANCELLED
    return _save_assessment(assessment, update_fields={"status"})


@transaction.atomic
def activate_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Activate a non-terminal assessment."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.is_active = True
    return _save_assessment(assessment, update_fields={"is_active"})


@transaction.atomic
def deactivate_payment_provider_risk_assessment(
    assessment_id: UUID,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Deactivate an assessment without changing its lifecycle status."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    if assessment.is_completed:
        raise ValidationError(
            {"status": "Completed assessments cannot be deactivated."}
        )

    assessment.is_active = False
    return _save_assessment(assessment, update_fields={"is_active"})


@transaction.atomic
def assign_payment_provider_risk_assessment_owner(
    assessment_id: UUID,
    *,
    owner,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Assign or clear the user responsible for managing an assessment."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.owner = owner
    return _save_assessment(assessment, update_fields={"owner"})


@transaction.atomic
def assign_payment_provider_risk_assessment_assessor(
    assessment_id: UUID,
    *,
    assessed_by,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Assign or clear the user responsible for conducting an assessment."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.assessed_by = assessed_by
    return _save_assessment(assessment, update_fields={"assessed_by"})


@transaction.atomic
def assign_payment_provider_risk_assessment_reviewer(
    assessment_id: UUID,
    *,
    reviewed_by,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Assign or clear the user responsible for reviewing an assessment."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.reviewed_by = reviewed_by
    return _save_assessment(assessment, update_fields={"reviewed_by"})


@transaction.atomic
def update_payment_provider_risk_assessment_metadata(
    assessment_id: UUID,
    metadata: dict,
    *,
    merge: bool = True,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Merge or replace an assessment's non-sensitive metadata."""
    metadata = _validate_metadata(metadata)

    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    if merge:
        updated_metadata = {
            **assessment.metadata,
            **metadata,
        }
    else:
        updated_metadata = dict(metadata)

    assessment.metadata = updated_metadata
    return _save_assessment(assessment, update_fields={"metadata"})


@transaction.atomic
def remove_payment_provider_risk_assessment_metadata_keys(
    assessment_id: UUID,
    keys: Iterable[str],
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Remove selected keys from assessment metadata."""
    if isinstance(keys, str):
        raise ValidationError({"keys": "Provide an iterable of metadata keys."})

    try:
        keys = set(keys)
    except TypeError as exc:
        raise ValidationError(
            {"keys": "Metadata keys must be an iterable of strings."}
        ) from exc

    if not all(isinstance(key, str) for key in keys):
        raise ValidationError(
            {"keys": "Every metadata key must be a string."}
        )

    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.metadata = {
        key: value
        for key, value in assessment.metadata.items()
        if key not in keys
    }

    return _save_assessment(assessment, update_fields={"metadata"})


@transaction.atomic
def add_payment_provider_risk_assessment_tags(
    assessment_id: UUID,
    tags: Iterable[str],
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Add unique, normalized tags to an assessment."""
    if isinstance(tags, str):
        raise ValidationError({"tags": "Provide an iterable of tag strings."})

    try:
        normalized_tags = [tag.strip() for tag in tags]
    except (TypeError, AttributeError) as exc:
        raise ValidationError(
            {"tags": "Every tag must be a string."}
        ) from exc

    if not all(isinstance(tag, str) for tag in normalized_tags):
        raise ValidationError({"tags": "Every tag must be a string."})

    normalized_tags = [tag for tag in normalized_tags if tag]

    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    existing_tags = assessment.tags
    assessment.tags = list(
        dict.fromkeys(existing_tags + normalized_tags)
    )

    return _save_assessment(assessment, update_fields={"tags"})


@transaction.atomic
def remove_payment_provider_risk_assessment_tags(
    assessment_id: UUID,
    tags: Iterable[str],
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Remove selected tags from an assessment."""
    if isinstance(tags, str):
        raise ValidationError({"tags": "Provide an iterable of tag strings."})

    try:
        tags_to_remove = {
            tag.strip()
            for tag in tags
            if isinstance(tag, str) and tag.strip()
        }
    except TypeError as exc:
        raise ValidationError(
            {"tags": "Tags must be supplied as an iterable of strings."}
        ) from exc

    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.tags = [
        tag for tag in assessment.tags if tag not in tags_to_remove
    ]

    return _save_assessment(assessment, update_fields={"tags"})


@transaction.atomic
def schedule_payment_provider_risk_assessment_review(
    assessment_id: UUID,
    next_review_at,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Set or clear the next scheduled review timestamp."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.next_review_at = next_review_at
    return _save_assessment(assessment, update_fields={"next_review_at"})


@transaction.atomic
def set_payment_provider_risk_assessment_expiry(
    assessment_id: UUID,
    expires_at,
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """Set or clear the assessment expiry timestamp."""
    assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    _ensure_not_terminal(assessment)

    assessment.expires_at = expires_at
    return _save_assessment(assessment, update_fields={"expires_at"})


@transaction.atomic
def create_payment_provider_risk_assessment_revision(
    assessment_id: UUID,
    data: dict[str, Any],
    *,
    payment_provider_id=None,
) -> PaymentProviderRiskAssessment:
    """
    Create a new assessment revision based on an existing assessment.

    The original assessment remains unchanged and provides the historical
    record for the previous version.
    """
    validated_data = _validate_assessment_data(data)

    source_assessment = _get_assessment_or_raise(
        assessment_id,
        payment_provider_id=payment_provider_id,
        for_update=True,
    )

    revision_data = {
        "payment_provider": source_assessment.payment_provider,
        "compliance_record": source_assessment.compliance_record,
        "assessment_type": source_assessment.assessment_type,
        "status": PaymentProviderRiskAssessment.Status.DRAFT,
        "risk_category": source_assessment.risk_category,
        "risk_level": PaymentProviderRiskAssessment.RiskLevel.NOT_ASSESSED,
        "assessment_method": source_assessment.assessment_method,
        "title": source_assessment.title,
        "description": source_assessment.description,
        "assessment_reference": source_assessment.assessment_reference,
        "external_id": source_assessment.external_id,
        "assessment_scope": source_assessment.assessment_scope,
        "assessment_criteria": source_assessment.assessment_criteria,
        "methodology": source_assessment.methodology,
        "risk_factors": source_assessment.risk_factors,
        "control_assessment": source_assessment.control_assessment,
        "findings": source_assessment.findings,
        "recommendations": source_assessment.recommendations,
        "mitigation_plan": source_assessment.mitigation_plan,
        "treatment_strategy": PaymentProviderRiskAssessment.TreatmentStrategy.UNDECIDED,
        "evidence": source_assessment.evidence,
        "assumptions": source_assessment.assumptions,
        "limitations": source_assessment.limitations,
        "tags": source_assessment.tags,
        "owner": source_assessment.owner,
        "source": source_assessment.source,
        "version": source_assessment.version + 1,
        "is_active": True,
        "is_sensitive": source_assessment.is_sensitive,
        "metadata": dict(source_assessment.metadata),
    }

    revision_data.update(validated_data)

    protected_revision_fields = {
        "payment_provider",
        "payment_provider_id",
        "version",
        "status",
        "review_decision",
        "reviewed_by",
        "reviewed_by_id",
        "reviewed_at",
        "approved_at",
        "assessed_at",
        "risk_level",
    }

    for field_name in protected_revision_fields:
        if field_name in validated_data:
            raise ValidationError(
                {
                    field_name: "This field is controlled by the revision workflow."
                }
            )

    revision_data["status"] = PaymentProviderRiskAssessment.Status.DRAFT
    revision_data["review_decision"] = (
        PaymentProviderRiskAssessment.ReviewDecision.PENDING
    )
    revision_data["reviewed_by"] = None
    revision_data["reviewed_at"] = None
    revision_data["approved_at"] = None
    revision_data["assessed_at"] = None
    revision_data["risk_level"] = PaymentProviderRiskAssessment.RiskLevel.NOT_ASSESSED
    revision_data["version"] = source_assessment.version + 1

    for field_name in (
        "likelihood_score",
        "impact_score",
        "inherent_risk_score",
        "residual_risk_score",
        "risk_score",
    ):
        revision_data[field_name] = None

    revision = PaymentProviderRiskAssessment(**revision_data)
    revision.full_clean()
    revision.save()

    return revision


@transaction.atomic
def bulk_activate_payment_provider_risk_assessments(
    assessment_ids: Iterable[UUID],
    *,
    payment_provider_id=None,
) -> int:
    """Activate multiple non-terminal assessments atomically."""
    return _bulk_update_assessment_active_state(
        assessment_ids,
        is_active=True,
        payment_provider_id=payment_provider_id,
    )


@transaction.atomic
def bulk_deactivate_payment_provider_risk_assessments(
    assessment_ids: Iterable[UUID],
    *,
    payment_provider_id=None,
) -> int:
    """Deactivate multiple non-terminal assessments atomically."""
    return _bulk_update_assessment_active_state(
        assessment_ids,
        is_active=False,
        payment_provider_id=payment_provider_id,
    )


def _bulk_update_assessment_active_state(
    assessment_ids: Iterable[UUID],
    *,
    is_active: bool,
    payment_provider_id=None,
) -> int:
    if isinstance(assessment_ids, (str, bytes)):
        raise ValidationError(
            {"assessment_ids": "Provide an iterable of assessment IDs."}
        )

    try:
        unique_ids = list(dict.fromkeys(assessment_ids))
    except TypeError as exc:
        raise ValidationError(
            {"assessment_ids": "Assessment IDs must be valid identifiers."}
        ) from exc

    if not unique_ids:
        return 0

    queryset = PaymentProviderRiskAssessment.objects.select_for_update().filter(
        id__in=unique_ids
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(payment_provider_id=payment_provider_id)

    assessments = list(queryset)

    if len(assessments) != len(unique_ids):
        raise ValidationError(
            {"assessment_ids": "One or more assessments do not exist in the requested scope."}
        )

    for assessment in assessments:
        if assessment.status in PAYMENT_PROVIDER_RISK_ASSESSMENT_TERMINAL_STATUSES:
            raise ValidationError(
                {
                    "assessment_ids": (
                        "Completed assessments cannot have their active state changed."
                    )
                }
            )

    for assessment in assessments:
        assessment.is_active = is_active
        assessment.full_clean()

    for assessment in assessments:
        assessment.save(update_fields={"is_active", "updated_at"})

    return len(assessments)


def get_payment_provider_risk_assessments_service(
    *,
    payment_provider_id=None,
    is_active=None,
    **filters,
):
    """Return assessments using the shared selector filtering interface."""
    return get_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        is_active=is_active,
        **filters,
    )


def filter_payment_provider_risk_assessments_service(
    queryset=None,
    **filters,
):
    """Apply the selector's supported filters to an assessment queryset."""
    return filter_payment_provider_risk_assessments(
        queryset,
        **filters,
    )


def get_payment_provider_risk_assessments_by_provider_service(
    payment_provider_id,
):
    return get_payment_provider_risk_assessments_by_provider(
        payment_provider_id
    )


def get_active_payment_provider_risk_assessments_service(
    payment_provider_id=None,
):
    return get_active_payment_provider_risk_assessments(
        payment_provider_id
    )


def get_inactive_payment_provider_risk_assessments_service(
    payment_provider_id=None,
):
    return get_inactive_payment_provider_risk_assessments(
        payment_provider_id
    )


def get_payment_provider_risk_assessments_by_status_service(
    status: str,
    payment_provider_id=None,
):
    return get_payment_provider_risk_assessments_by_status(
        status,
        payment_provider_id,
    )


def get_payment_provider_risk_assessments_by_risk_level_service(
    risk_level: str,
    payment_provider_id=None,
):
    return get_payment_provider_risk_assessments_by_risk_level(
        risk_level,
        payment_provider_id,
    )


def get_payment_provider_risk_assessments_by_category_service(
    risk_category: str,
    payment_provider_id=None,
):
    return get_payment_provider_risk_assessments_by_category(
        risk_category,
        payment_provider_id,
    )


def get_payment_provider_risk_assessments_requiring_attention_service(
    payment_provider_id=None,
):
    return get_payment_provider_risk_assessments_requiring_attention(
        payment_provider_id
    )


def get_overdue_payment_provider_risk_assessments_service(
    payment_provider_id=None,
):
    return get_overdue_payment_provider_risk_assessments(
        payment_provider_id
    )


def get_expired_payment_provider_risk_assessments_service(
    payment_provider_id=None,
):
    return get_expired_payment_provider_risk_assessments(
        payment_provider_id
    )


def get_pending_payment_provider_risk_assessments_service(
    payment_provider_id=None,
):
    return get_pending_payment_provider_risk_assessments(
        payment_provider_id
    )


def get_payment_provider_risk_assessments_under_review_service(
    payment_provider_id=None,
):
    return get_payment_provider_risk_assessments_under_review(
        payment_provider_id
    )


def get_approved_payment_provider_risk_assessments_service(
    payment_provider_id=None,
):
    return get_approved_payment_provider_risk_assessments(
        payment_provider_id
    )


def get_payment_provider_risk_assessments_by_compliance_record_service(
    compliance_record_id,
):
    return get_payment_provider_risk_assessments_by_compliance_record(
        compliance_record_id
    )


def get_payment_provider_risk_assessments_by_owner_service(owner_id):
    return get_payment_provider_risk_assessments_by_owner(owner_id)


def get_payment_provider_risk_assessments_by_assessor_service(assessed_by_id):
    return get_payment_provider_risk_assessments_by_assessor(assessed_by_id)


def get_payment_provider_risk_assessments_by_reviewer_service(reviewed_by_id):
    return get_payment_provider_risk_assessments_by_reviewer(reviewed_by_id)


def get_payment_provider_risk_assessment_by_reference_service(
    assessment_reference: str,
    payment_provider_id=None,
) -> Optional[PaymentProviderRiskAssessment]:
    return get_payment_provider_risk_assessment_by_reference(
        assessment_reference,
        payment_provider_id,
    )


def get_payment_provider_risk_assessment_by_external_id_service(
    external_id: str,
    payment_provider_id=None,
) -> Optional[PaymentProviderRiskAssessment]:
    return get_payment_provider_risk_assessment_by_external_id(
        external_id,
        payment_provider_id,
    )


def payment_provider_risk_assessment_exists_service(
    *,
    assessment_id=None,
    payment_provider_id=None,
    assessment_reference=None,
    external_id=None,
    **filters,
) -> bool:
    return payment_provider_risk_assessment_exists(
        assessment_id=assessment_id,
        payment_provider_id=payment_provider_id,
        assessment_reference=assessment_reference,
        external_id=external_id,
        **filters,
    )


def count_payment_provider_risk_assessments_service(
    *,
    payment_provider_id=None,
    **filters,
) -> int:
    return count_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        **filters,
    )


def get_payment_provider_risk_assessment_statistics(
    *,
    payment_provider_id=None,
) -> dict[str, Any]:
    """Return lifecycle and risk-level counts for the requested provider scope."""
    queryset = PaymentProviderRiskAssessment.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(payment_provider_id=payment_provider_id)

    return {
        "total": queryset.count(),
        "active": queryset.filter(is_active=True).count(),
        "inactive": queryset.filter(is_active=False).count(),
        "draft": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.DRAFT
        ).count(),
        "pending": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.PENDING
        ).count(),
        "in_progress": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.IN_PROGRESS
        ).count(),
        "under_review": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.UNDER_REVIEW
        ).count(),
        "approved": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
        ).count(),
        "rejected": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.REJECTED
        ).count(),
        "completed": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.COMPLETED
        ).count(),
        "expired": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.EXPIRED
        ).count(),
        "cancelled": queryset.filter(
            status=PaymentProviderRiskAssessment.Status.CANCELLED
        ).count(),
        "low_risk": queryset.filter(
            risk_level=PaymentProviderRiskAssessment.RiskLevel.LOW
        ).count(),
        "medium_risk": queryset.filter(
            risk_level=PaymentProviderRiskAssessment.RiskLevel.MEDIUM
        ).count(),
        "high_risk": queryset.filter(
            risk_level=PaymentProviderRiskAssessment.RiskLevel.HIGH
        ).count(),
        "critical_risk": queryset.filter(
            risk_level=PaymentProviderRiskAssessment.RiskLevel.CRITICAL
        ).count(),
        "requiring_attention": filter_payment_provider_risk_assessments(
            queryset,
            requires_attention=True,
        ).count(),
        "overdue_for_review": filter_payment_provider_risk_assessments(
            queryset,
            is_overdue_for_review=True,
        ).count(),
        "expired_by_date": filter_payment_provider_risk_assessments(
            queryset,
            is_expired=True,
        ).count(),
    }


def get_payment_provider_risk_assessment_risk_distribution(
    *,
    payment_provider_id=None,
) -> dict[str, int]:
    """Return assessment counts grouped by risk level."""
    queryset = PaymentProviderRiskAssessment.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(payment_provider_id=payment_provider_id)

    return {
        risk_level: queryset.filter(risk_level=risk_level).count()
        for risk_level, _label in PaymentProviderRiskAssessment.RiskLevel.choices
    }


def get_payment_provider_risk_assessment_status_distribution(
    *,
    payment_provider_id=None,
) -> dict[str, int]:
    """Return assessment counts grouped by lifecycle status."""
    queryset = PaymentProviderRiskAssessment.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(payment_provider_id=payment_provider_id)

    return {
        status: queryset.filter(status=status).count()
        for status, _label in PaymentProviderRiskAssessment.Status.choices
    }


def get_payment_provider_risk_assessment_queryset_service(
    *,
    select_related=None,
    prefetch_related=None,
):
    """Expose the optimized base queryset through the service layer."""
    return get_payment_provider_risk_assessment_queryset(
        select_related=select_related,
        prefetch_related=prefetch_related,
    )