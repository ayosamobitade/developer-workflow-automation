from typing import Optional
from uuid import UUID

from django.db.models import QuerySet, Q
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_risk_assessment import (
    PaymentProviderRiskAssessment,
)


def get_payment_provider_risk_assessment_queryset(
    *,
    select_related: Optional[tuple[str, ...]] = None,
    prefetch_related: Optional[tuple[str, ...]] = None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """
    Return the base risk assessment queryset with related objects optimized.

    Related foreign keys are loaded eagerly by default to avoid additional
    queries when accessing provider, compliance, or user information.
    """
    related_fields = select_related or (
        "payment_provider",
        "compliance_record",
        "owner",
        "assessed_by",
        "reviewed_by",
    )

    queryset = PaymentProviderRiskAssessment.objects.select_related(
        *related_fields
    )

    if prefetch_related:
        queryset = queryset.prefetch_related(*prefetch_related)

    return queryset


def filter_payment_provider_risk_assessments(
    queryset: Optional[QuerySet] = None,
    *,
    payment_provider_id=None,
    compliance_record_id=None,
    assessment_type=None,
    status=None,
    risk_category=None,
    risk_level=None,
    assessment_method=None,
    treatment_strategy=None,
    review_decision=None,
    owner_id=None,
    assessed_by_id=None,
    reviewed_by_id=None,
    assessment_reference=None,
    external_id=None,
    source=None,
    version=None,
    is_active=None,
    is_sensitive=None,
    requires_attention=None,
    is_completed=None,
    is_approved=None,
    is_expired=None,
    is_overdue_for_review=None,
    minimum_risk_score=None,
    maximum_risk_score=None,
    minimum_created_at=None,
    maximum_created_at=None,
    effective_at=None,
    search=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """
    Filter risk assessments using optional model attributes and derived states.

    String identifiers and choice values are normalized before filtering.
    """
    queryset = queryset if queryset is not None else (
        get_payment_provider_risk_assessment_queryset()
    )

    exact_filters = {
        "payment_provider_id": payment_provider_id,
        "compliance_record_id": compliance_record_id,
        "assessment_type": assessment_type,
        "status": status,
        "risk_category": risk_category,
        "risk_level": risk_level,
        "assessment_method": assessment_method,
        "treatment_strategy": treatment_strategy,
        "review_decision": review_decision,
        "owner_id": owner_id,
        "assessed_by_id": assessed_by_id,
        "reviewed_by_id": reviewed_by_id,
        "version": version,
        "is_active": is_active,
        "is_sensitive": is_sensitive,
    }

    for field_name, value in exact_filters.items():
        if value is not None:
            if isinstance(value, str):
                value = value.strip().upper()
            queryset = queryset.filter(**{field_name: value})

    string_filters = {
        "assessment_reference": assessment_reference,
        "external_id": external_id,
        "source": source,
    }

    for field_name, value in string_filters.items():
        if value is not None:
            value = value.strip()
            if value:
                queryset = queryset.filter(**{field_name: value})

    if requires_attention is True:
        queryset = queryset.filter(
            Q(risk_level__in=[
                PaymentProviderRiskAssessment.RiskLevel.HIGH,
                PaymentProviderRiskAssessment.RiskLevel.CRITICAL,
            ])
            | Q(status__in=[
                PaymentProviderRiskAssessment.Status.PENDING,
                PaymentProviderRiskAssessment.Status.UNDER_REVIEW,
                PaymentProviderRiskAssessment.Status.REJECTED,
            ])
        )
    elif requires_attention is False:
        queryset = queryset.exclude(
            Q(risk_level__in=[
                PaymentProviderRiskAssessment.RiskLevel.HIGH,
                PaymentProviderRiskAssessment.RiskLevel.CRITICAL,
            ])
            | Q(status__in=[
                PaymentProviderRiskAssessment.Status.PENDING,
                PaymentProviderRiskAssessment.Status.UNDER_REVIEW,
                PaymentProviderRiskAssessment.Status.REJECTED,
            ])
        )

    completed_statuses = (
        PaymentProviderRiskAssessment.Status.APPROVED,
        PaymentProviderRiskAssessment.Status.REJECTED,
        PaymentProviderRiskAssessment.Status.COMPLETED,
        PaymentProviderRiskAssessment.Status.EXPIRED,
        PaymentProviderRiskAssessment.Status.CANCELLED,
    )

    if is_completed is True:
        queryset = queryset.filter(status__in=completed_statuses)
    elif is_completed is False:
        queryset = queryset.exclude(status__in=completed_statuses)

    if is_approved is True:
        queryset = queryset.filter(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
        )
    elif is_approved is False:
        queryset = queryset.exclude(
            status=PaymentProviderRiskAssessment.Status.APPROVED,
            review_decision=PaymentProviderRiskAssessment.ReviewDecision.APPROVED,
        )

    now = timezone.now()

    if is_expired is True:
        queryset = queryset.filter(
            expires_at__isnull=False,
            expires_at__lte=now,
        )
    elif is_expired is False:
        queryset = queryset.filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now)
        )

    if is_overdue_for_review is True:
        queryset = queryset.filter(
            next_review_at__isnull=False,
            next_review_at__lte=now,
        )
    elif is_overdue_for_review is False:
        queryset = queryset.filter(
            Q(next_review_at__isnull=True) | Q(next_review_at__gt=now)
        )

    if minimum_risk_score is not None:
        queryset = queryset.filter(risk_score__gte=minimum_risk_score)

    if maximum_risk_score is not None:
        queryset = queryset.filter(risk_score__lte=maximum_risk_score)

    if minimum_created_at is not None:
        queryset = queryset.filter(created_at__gte=minimum_created_at)

    if maximum_created_at is not None:
        queryset = queryset.filter(created_at__lte=maximum_created_at)

    if effective_at is not None:
        queryset = queryset.filter(
            Q(effective_at__isnull=True) | Q(effective_at__lte=effective_at),
            Q(expires_at__isnull=True) | Q(expires_at__gte=effective_at),
        )

    if search:
        search = search.strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(assessment_reference__icontains=search)
                | Q(external_id__icontains=search)
                | Q(source__icontains=search)
                | Q(review_notes__icontains=search)
            )

    return queryset.order_by("-created_at", "-id")


def get_payment_provider_risk_assessments(
    *,
    payment_provider_id=None,
    is_active=None,
    **filters,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return risk assessments, optionally scoped to a provider."""
    queryset = get_payment_provider_risk_assessment_queryset()

    if payment_provider_id is not None:
        queryset = queryset.filter(payment_provider_id=payment_provider_id)

    if is_active is not None:
        filters["is_active"] = is_active

    return filter_payment_provider_risk_assessments(
        queryset,
        **filters,
    )


def get_payment_provider_risk_assessments_by_provider(
    payment_provider_id,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return all assessments belonging to a payment provider."""
    return get_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
    )


def get_active_payment_provider_risk_assessments(
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return active risk assessments, optionally scoped to a provider."""
    return get_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        is_active=True,
    )


def get_inactive_payment_provider_risk_assessments(
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return inactive risk assessments, optionally scoped to a provider."""
    return get_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        is_active=False,
    )


def get_payment_provider_risk_assessment_by_id(
    assessment_id: UUID,
) -> Optional[PaymentProviderRiskAssessment]:
    """Return a risk assessment by its primary key, or None."""
    return get_payment_provider_risk_assessment_queryset().filter(
        id=assessment_id
    ).first()


def get_payment_provider_risk_assessment_by_id_or_none(
    assessment_id: UUID,
) -> Optional[PaymentProviderRiskAssessment]:
    """Return a risk assessment by ID, or None when it does not exist."""
    return get_payment_provider_risk_assessment_by_id(assessment_id)


def get_payment_provider_risk_assessment_by_provider_and_id(
    payment_provider_id,
    assessment_id: UUID,
) -> Optional[PaymentProviderRiskAssessment]:
    """Return an assessment only when it belongs to the specified provider."""
    return get_payment_provider_risk_assessment_queryset().filter(
        payment_provider_id=payment_provider_id,
        id=assessment_id,
    ).first()


def get_payment_provider_risk_assessment_by_reference(
    assessment_reference: str,
    payment_provider_id=None,
) -> Optional[PaymentProviderRiskAssessment]:
    """Return an assessment by its internal reference."""
    if not assessment_reference:
        return None

    queryset = get_payment_provider_risk_assessment_queryset().filter(
        assessment_reference=assessment_reference.strip()
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    return queryset.first()


def get_payment_provider_risk_assessment_by_external_id(
    external_id: str,
    payment_provider_id=None,
) -> Optional[PaymentProviderRiskAssessment]:
    """Return an assessment by its external system identifier."""
    if not external_id:
        return None

    queryset = get_payment_provider_risk_assessment_queryset().filter(
        external_id=external_id.strip()
    )

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    return queryset.first()


def get_payment_provider_risk_assessments_by_status(
    status: str,
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments matching a lifecycle status."""
    filters = {"status": status}

    if payment_provider_id is not None:
        filters["payment_provider_id"] = payment_provider_id

    return filter_payment_provider_risk_assessments(**filters)


def get_payment_provider_risk_assessments_by_risk_level(
    risk_level: str,
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments matching a risk level."""
    filters = {"risk_level": risk_level}

    if payment_provider_id is not None:
        filters["payment_provider_id"] = payment_provider_id

    return filter_payment_provider_risk_assessments(**filters)


def get_payment_provider_risk_assessments_by_category(
    risk_category: str,
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments matching a risk category."""
    filters = {"risk_category": risk_category}

    if payment_provider_id is not None:
        filters["payment_provider_id"] = payment_provider_id

    return filter_payment_provider_risk_assessments(**filters)


def get_payment_provider_risk_assessments_requiring_attention(
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return high-priority assessments requiring attention."""
    return filter_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        requires_attention=True,
    )


def get_overdue_payment_provider_risk_assessments(
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments whose next review date has passed."""
    return filter_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        is_overdue_for_review=True,
    )


def get_expired_payment_provider_risk_assessments(
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments whose expiry date has passed."""
    return filter_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        is_expired=True,
    )


def get_pending_payment_provider_risk_assessments(
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments awaiting processing or review."""
    return filter_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        status=PaymentProviderRiskAssessment.Status.PENDING,
    )


def get_payment_provider_risk_assessments_under_review(
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments currently under review."""
    return filter_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        status=PaymentProviderRiskAssessment.Status.UNDER_REVIEW,
    )


def get_approved_payment_provider_risk_assessments(
    payment_provider_id=None,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments with an approved status and review decision."""
    return filter_payment_provider_risk_assessments(
        payment_provider_id=payment_provider_id,
        is_approved=True,
    )


def get_payment_provider_risk_assessments_by_compliance_record(
    compliance_record_id,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments associated with a compliance record."""
    return get_payment_provider_risk_assessment_queryset().filter(
        compliance_record_id=compliance_record_id
    ).order_by("-created_at", "-id")


def get_payment_provider_risk_assessments_by_owner(
    owner_id,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments assigned to a specific owner."""
    return get_payment_provider_risk_assessment_queryset().filter(
        owner_id=owner_id
    ).order_by("-created_at", "-id")


def get_payment_provider_risk_assessments_by_assessor(
    assessed_by_id,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments conducted by a specific assessor."""
    return get_payment_provider_risk_assessment_queryset().filter(
        assessed_by_id=assessed_by_id
    ).order_by("-created_at", "-id")


def get_payment_provider_risk_assessments_by_reviewer(
    reviewed_by_id,
) -> QuerySet[PaymentProviderRiskAssessment]:
    """Return assessments reviewed by a specific reviewer."""
    return get_payment_provider_risk_assessment_queryset().filter(
        reviewed_by_id=reviewed_by_id
    ).order_by("-created_at", "-id")


def payment_provider_risk_assessment_exists(
    *,
    assessment_id=None,
    payment_provider_id=None,
    assessment_reference=None,
    external_id=None,
    **filters,
) -> bool:
    """Check whether a matching risk assessment exists."""
    queryset = PaymentProviderRiskAssessment.objects.all()

    if assessment_id is not None:
        queryset = queryset.filter(id=assessment_id)

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    if assessment_reference:
        queryset = queryset.filter(
            assessment_reference=assessment_reference.strip()
        )

    if external_id:
        queryset = queryset.filter(external_id=external_id.strip())

    if filters:
        queryset = filter_payment_provider_risk_assessments(
            queryset,
            **filters,
        )

    return queryset.exists()


def count_payment_provider_risk_assessments(
    *,
    payment_provider_id=None,
    **filters,
) -> int:
    """Count risk assessments matching the supplied filters."""
    queryset = PaymentProviderRiskAssessment.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    if filters:
        queryset = filter_payment_provider_risk_assessments(
            queryset,
            **filters,
        )

    return queryset.count()


def count_payment_provider_risk_assessments_by_status(
    *,
    payment_provider_id=None,
    status=None,
) -> int:
    """Count assessments matching a lifecycle status."""
    queryset = PaymentProviderRiskAssessment.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    if status is not None:
        queryset = queryset.filter(status=status.strip().upper())

    return queryset.count()


def count_payment_provider_risk_assessments_by_risk_level(
    *,
    payment_provider_id=None,
    risk_level=None,
) -> int:
    """Count assessments matching a risk level."""
    queryset = PaymentProviderRiskAssessment.objects.all()

    if payment_provider_id is not None:
        queryset = queryset.filter(
            payment_provider_id=payment_provider_id
        )

    if risk_level is not None:
        queryset = queryset.filter(risk_level=risk_level.strip().upper())

    return queryset.count()