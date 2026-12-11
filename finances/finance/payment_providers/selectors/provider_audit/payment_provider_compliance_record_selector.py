from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_compliance_record import (
    PaymentProviderComplianceRecord,
)


def get_payment_provider_compliance_record_queryset() -> QuerySet:
    """
    Return the optimized base queryset for compliance records.

    Provider and user relationships are selected eagerly to avoid additional
    database queries when records are serialized or inspected.
    """
    return (
        PaymentProviderComplianceRecord.objects.select_related(
            "payment_provider",
            "owner",
            "verified_by",
        )
        .order_by("-created_at", "-id")
    )


def filter_payment_provider_compliance_records(
    queryset: QuerySet | None = None,
    **filters,
) -> QuerySet:
    """
    Apply supported filters to a compliance-record queryset.

    Supported filters:
        payment_provider, payment_provider_id
        record_type, status, severity, authority_type
        verification_status
        owner, owner_id, verified_by, verified_by_id
        requirement_code, requirement_name
        authority_name, jurisdiction
        reference_number, certificate_number
        source, external_id
        issued_after, issued_before
        effective_after, effective_before
        expires_after, expires_before
        reviewed_after, reviewed_before
        next_review_after, next_review_before
        created_after, created_before
        updated_after, updated_before
        has_owner, has_verifier, has_expiry, has_certificate
        is_expired, expiring_before, expiring_after
        review_due, review_overdue
        search
    """
    if queryset is None:
        queryset = get_payment_provider_compliance_record_queryset()

    supported_filters = {
        "payment_provider",
        "payment_provider_id",
        "record_type",
        "status",
        "severity",
        "authority_type",
        "verification_status",
        "owner",
        "owner_id",
        "verified_by",
        "verified_by_id",
        "requirement_code",
        "requirement_name",
        "authority_name",
        "jurisdiction",
        "reference_number",
        "certificate_number",
        "source",
        "external_id",
        "issued_after",
        "issued_before",
        "effective_after",
        "effective_before",
        "expires_after",
        "expires_before",
        "reviewed_after",
        "reviewed_before",
        "next_review_after",
        "next_review_before",
        "created_after",
        "created_before",
        "updated_after",
        "updated_before",
        "has_owner",
        "has_verifier",
        "has_expiry",
        "has_certificate",
        "is_expired",
        "expiring_before",
        "expiring_after",
        "review_due",
        "review_overdue",
        "search",
    }

    unknown_filters = set(filters) - supported_filters
    if unknown_filters:
        raise ValueError(
            "Unsupported compliance record filter(s): "
            + ", ".join(sorted(unknown_filters))
        )

    exact_fields = (
        "payment_provider",
        "payment_provider_id",
        "owner",
        "owner_id",
        "verified_by",
        "verified_by_id",
        "source",
        "external_id",
        "jurisdiction",
    )

    for field_name in exact_fields:
        value = filters.get(field_name)
        if value is not None:
            queryset = queryset.filter(**{field_name: value})

    choice_fields = (
        "record_type",
        "status",
        "severity",
        "authority_type",
        "verification_status",
    )

    for field_name in choice_fields:
        value = filters.get(field_name)
        if value is not None:
            if isinstance(value, (list, tuple, set)):
                normalized_values = [
                    str(item).strip().upper()
                    for item in value
                    if item is not None
                ]
                queryset = queryset.filter(
                    **{f"{field_name}__in": normalized_values}
                )
            else:
                queryset = queryset.filter(
                    **{field_name: str(value).strip().upper()}
                )

    text_fields = (
        "requirement_code",
        "requirement_name",
        "authority_name",
        "reference_number",
        "certificate_number",
    )

    for field_name in text_fields:
        value = filters.get(field_name)
        if value is not None:
            queryset = queryset.filter(
                **{f"{field_name}__iexact": str(value).strip()}
            )

    date_filters = {
        "issued_after": "issued_at__gte",
        "issued_before": "issued_at__lte",
        "effective_after": "effective_at__gte",
        "effective_before": "effective_at__lte",
        "expires_after": "expires_at__gte",
        "expires_before": "expires_at__lte",
        "reviewed_after": "last_reviewed_at__gte",
        "reviewed_before": "last_reviewed_at__lte",
        "next_review_after": "next_review_at__gte",
        "next_review_before": "next_review_at__lte",
        "created_after": "created_at__gte",
        "created_before": "created_at__lte",
        "updated_after": "updated_at__gte",
        "updated_before": "updated_at__lte",
    }

    for filter_name, lookup in date_filters.items():
        value = filters.get(filter_name)
        if value is not None:
            queryset = queryset.filter(**{lookup: value})

    boolean_filters = {
        "has_owner": "owner__isnull",
        "has_verifier": "verified_by__isnull",
        "has_expiry": "expires_at__isnull",
        "has_certificate": "certificate_number",
    }

    for filter_name, lookup in boolean_filters.items():
        value = filters.get(filter_name)
        if value is None:
            continue

        if filter_name == "has_certificate":
            if value:
                queryset = queryset.exclude(certificate_number="")
            else:
                queryset = queryset.filter(certificate_number="")
        else:
            queryset = queryset.filter(**{lookup: not value})

    now = timezone.now()

    is_expired = filters.get("is_expired")
    if is_expired is not None:
        if is_expired:
            queryset = queryset.filter(
                expires_at__isnull=False,
                expires_at__lt=now,
            )
        else:
            queryset = queryset.filter(
                Q(expires_at__isnull=True) | Q(expires_at__gte=now)
            )

    expiring_before = filters.get("expiring_before")
    if expiring_before is not None:
        queryset = queryset.filter(
            expires_at__isnull=False,
            expires_at__lte=expiring_before,
            expires_at__gte=now,
        )

    expiring_after = filters.get("expiring_after")
    if expiring_after is not None:
        queryset = queryset.filter(
            expires_at__isnull=False,
            expires_at__gte=expiring_after,
        )

    review_due = filters.get("review_due")
    if review_due is not None:
        if review_due:
            queryset = queryset.filter(
                next_review_at__isnull=False,
                next_review_at__lte=now,
            )
        else:
            queryset = queryset.filter(
                Q(next_review_at__isnull=True) | Q(next_review_at__gt=now)
            )

    review_overdue = filters.get("review_overdue")
    if review_overdue is not None:
        if review_overdue:
            queryset = queryset.filter(
                next_review_at__isnull=False,
                next_review_at__lt=now,
                status__in=[
                    PaymentProviderComplianceRecord.Status.PENDING,
                    PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
                    PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
                    PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
                    PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
                    PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
                ],
            )
        else:
            queryset = queryset.exclude(
                next_review_at__isnull=False,
                next_review_at__lt=now,
                status__in=[
                    PaymentProviderComplianceRecord.Status.PENDING,
                    PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
                    PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
                    PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
                    PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
                    PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
                ],
            )

    search = filters.get("search")
    if search:
        search = str(search).strip()
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(requirement_code__icontains=search)
                | Q(requirement_name__icontains=search)
                | Q(authority_name__icontains=search)
                | Q(jurisdiction__icontains=search)
                | Q(reference_number__icontains=search)
                | Q(certificate_number__icontains=search)
                | Q(source__icontains=search)
                | Q(external_id__icontains=search)
                | Q(notes__icontains=search)
                | Q(payment_provider__name__icontains=search)
                | Q(payment_provider__code__icontains=search)
            )

    return queryset.distinct()


def get_payment_provider_compliance_records(**filters) -> QuerySet:
    """Return compliance records matching the supplied filters."""
    ordering = filters.pop("ordering", None)
    queryset = filter_payment_provider_compliance_records(**filters)

    allowed_ordering_fields = {
        "created_at",
        "-created_at",
        "updated_at",
        "-updated_at",
        "title",
        "-title",
        "record_type",
        "-record_type",
        "status",
        "-status",
        "severity",
        "-severity",
        "expires_at",
        "-expires_at",
        "next_review_at",
        "-next_review_at",
        "effective_at",
        "-effective_at",
        "jurisdiction",
        "-jurisdiction",
    }

    if ordering:
        ordering_fields = (
            [ordering] if isinstance(ordering, str) else list(ordering)
        )
        valid_ordering = [
            field
            for field in ordering_fields
            if field in allowed_ordering_fields
        ]
        if valid_ordering:
            queryset = queryset.order_by(*valid_ordering)

    return queryset


def get_payment_provider_compliance_record(record_id):
    """Retrieve a single compliance record by its primary key."""
    try:
        return get_payment_provider_compliance_record_queryset().get(
            pk=record_id
        )
    except (
        PaymentProviderComplianceRecord.DoesNotExist,
        ValueError,
        TypeError,
    ):
        return None


def get_payment_provider_compliance_records_for_provider(
    payment_provider,
) -> QuerySet:
    """Return all compliance records belonging to a provider."""
    return get_payment_provider_compliance_record_queryset().filter(
        payment_provider=payment_provider
    )


def get_payment_provider_compliance_records_for_provider_id(
    payment_provider_id,
) -> QuerySet:
    """Return compliance records using a provider primary key."""
    return get_payment_provider_compliance_record_queryset().filter(
        payment_provider_id=payment_provider_id
    )


def get_payment_provider_compliance_records_for_record_type(
    record_type,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records of a specific compliance type."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        record_type=str(record_type).strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_status(
    status,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records with a specific compliance status."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        status=str(status).strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_severity(
    severity,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records with a specific severity."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        severity=str(severity).strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_authority_type(
    authority_type,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records issued under a specific authority type."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        authority_type=str(authority_type).strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_verification_status(
    verification_status,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records with a specific evidence verification status."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        verification_status=str(verification_status).strip().upper()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_owner(owner) -> QuerySet:
    """Return compliance records assigned to a specific owner."""
    return get_payment_provider_compliance_record_queryset().filter(
        owner=owner
    )


def get_payment_provider_compliance_records_for_owner_id(
    owner_id,
) -> QuerySet:
    """Return compliance records assigned to a user by primary key."""
    return get_payment_provider_compliance_record_queryset().filter(
        owner_id=owner_id
    )


def get_payment_provider_compliance_records_for_verifier(
    verified_by,
) -> QuerySet:
    """Return compliance records verified by a specific user."""
    return get_payment_provider_compliance_record_queryset().filter(
        verified_by=verified_by
    )


def get_payment_provider_compliance_records_for_verifier_id(
    verified_by_id,
) -> QuerySet:
    """Return compliance records verified by a user primary key."""
    return get_payment_provider_compliance_record_queryset().filter(
        verified_by_id=verified_by_id
    )


def get_payment_provider_compliance_records_for_jurisdiction(
    jurisdiction,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return compliance records for a jurisdiction."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        jurisdiction__iexact=str(jurisdiction).strip()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_requirement_code(
    requirement_code,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records matching a regulatory or policy requirement code."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        requirement_code__iexact=str(requirement_code).strip()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_reference_number(
    reference_number,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records matching an external reference number."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        reference_number__iexact=str(reference_number).strip()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_certificate_number(
    certificate_number,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records matching a certificate number."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        certificate_number__iexact=str(certificate_number).strip()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def get_payment_provider_compliance_records_for_external_id(
    external_id,
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records matching an external system identifier."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        external_id__iexact=str(external_id).strip()
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_compliant_records(
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records currently marked compliant."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        status=PaymentProviderComplianceRecord.Status.COMPLIANT
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_non_compliant_records(
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records that are non-compliant or partially compliant."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        status__in=[
            PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
            PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_remediation_records(
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records requiring or undergoing remediation."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        status__in=[
            PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
            PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_expired_compliance_records(
    *,
    payment_provider=None,
    at=None,
) -> QuerySet:
    """Return records whose expiry date has passed."""
    at = at or timezone.now()

    queryset = get_payment_provider_compliance_record_queryset().filter(
        expires_at__isnull=False,
        expires_at__lt=at,
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_expiring_compliance_records(
    *,
    payment_provider=None,
    before=None,
    after=None,
) -> QuerySet:
    """
    Return records expiring within the requested time window.

    If no bounds are provided, records expiring in the next 30 days are
    returned.
    """
    now = timezone.now()
    after = after or now
    before = before or (now + timezone.timedelta(days=30))

    queryset = get_payment_provider_compliance_record_queryset().filter(
        expires_at__isnull=False,
        expires_at__gte=after,
        expires_at__lte=before,
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_pending_compliance_records(
    *,
    payment_provider=None,
) -> QuerySet:
    """Return compliance records awaiting review or a decision."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        status__in=[
            PaymentProviderComplianceRecord.Status.DRAFT,
            PaymentProviderComplianceRecord.Status.PENDING,
            PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_unverified_compliance_records(
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records whose evidence has not yet been verified."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        verification_status__in=[
            PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED,
            PaymentProviderComplianceRecord.VerificationStatus.PENDING,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_failed_verification_records(
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records whose compliance evidence failed verification."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        verification_status=(
            PaymentProviderComplianceRecord.VerificationStatus.FAILED
        )
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_critical_compliance_records(
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records with critical severity."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        severity=PaymentProviderComplianceRecord.Severity.CRITICAL
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_high_risk_compliance_records(
    *,
    payment_provider=None,
) -> QuerySet:
    """Return records with high or critical severity."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        severity__in=[
            PaymentProviderComplianceRecord.Severity.HIGH,
            PaymentProviderComplianceRecord.Severity.CRITICAL,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_compliance_reviews_due(
    *,
    payment_provider=None,
    at=None,
) -> QuerySet:
    """Return records whose next review date is due or overdue."""
    at = at or timezone.now()

    queryset = get_payment_provider_compliance_record_queryset().filter(
        next_review_at__isnull=False,
        next_review_at__lte=at,
        status__in=[
            PaymentProviderComplianceRecord.Status.PENDING,
            PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
            PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
            PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
            PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
            PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
        ],
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_compliance_reviews_overdue(
    *,
    payment_provider=None,
    at=None,
) -> QuerySet:
    """Return records with an overdue review date."""
    at = at or timezone.now()

    queryset = get_payment_provider_compliance_record_queryset().filter(
        next_review_at__isnull=False,
        next_review_at__lt=at,
        status__in=[
            PaymentProviderComplianceRecord.Status.PENDING,
            PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
            PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
            PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
            PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
            PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
        ],
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_recent_payment_provider_compliance_records(
    *,
    payment_provider=None,
    limit=100,
) -> QuerySet:
    """Return the most recently created compliance records."""
    if not isinstance(limit, int):
        raise ValueError("limit must be an integer.")

    if limit <= 0:
        return get_payment_provider_compliance_record_queryset().none()

    queryset = get_payment_provider_compliance_record_queryset()

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset[:limit]


def get_payment_provider_compliance_record_statistics(
    *,
    payment_provider=None,
) -> dict:
    """
    Return grouped compliance-record counts.

    The result contains totals by record type, status, severity, authority
    type, and verification status, along with useful aggregate totals.
    """
    from django.db.models import Count

    queryset = PaymentProviderComplianceRecord.objects.all()

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    now = timezone.now()

    return {
        "total": queryset.count(),
        "by_record_type": {
            item["record_type"]: item["total"]
            for item in queryset.values("record_type").annotate(
                total=Count("id")
            )
        },
        "by_status": {
            item["status"]: item["total"]
            for item in queryset.values("status").annotate(
                total=Count("id")
            )
        },
        "by_severity": {
            item["severity"]: item["total"]
            for item in queryset.values("severity").annotate(
                total=Count("id")
            )
        },
        "by_authority_type": {
            item["authority_type"]: item["total"]
            for item in queryset.values("authority_type").annotate(
                total=Count("id")
            )
        },
        "by_verification_status": {
            item["verification_status"]: item["total"]
            for item in queryset.values("verification_status").annotate(
                total=Count("id")
            )
        },
        "compliant": queryset.filter(
            status=PaymentProviderComplianceRecord.Status.COMPLIANT
        ).count(),
        "non_compliant": queryset.filter(
            status__in=[
                PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
                PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
            ]
        ).count(),
        "expired": queryset.filter(
            expires_at__isnull=False,
            expires_at__lt=now,
        ).count(),
        "expiring_soon": queryset.filter(
            expires_at__isnull=False,
            expires_at__gte=now,
            expires_at__lte=now + timezone.timedelta(days=30),
        ).count(),
        "review_due": queryset.filter(
            next_review_at__isnull=False,
            next_review_at__lte=now,
            status__in=[
                PaymentProviderComplianceRecord.Status.PENDING,
                PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
                PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
                PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
                PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
                PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
            ],
        ).count(),
        "critical": queryset.filter(
            severity=PaymentProviderComplianceRecord.Severity.CRITICAL
        ).count(),
    }


def count_payment_provider_compliance_records(
    *,
    payment_provider=None,
    **filters,
) -> int:
    """Count compliance records matching optional provider and filters."""
    queryset = filter_payment_provider_compliance_records(**filters)

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset.count()


def list_payment_provider_compliance_records_for_export(
    *,
    payment_provider=None,
    record_type=None,
    status=None,
    severity=None,
    jurisdiction=None,
    created_after=None,
    created_before=None,
    expires_after=None,
    expires_before=None,
) -> QuerySet:
    """
    Return a filtered queryset suitable for compliance-record export.

    The queryset remains lazy so callers can stream or paginate large exports.
    """
    filters = {}

    if record_type is not None:
        filters["record_type"] = record_type

    if status is not None:
        filters["status"] = status

    if severity is not None:
        filters["severity"] = severity

    if jurisdiction is not None:
        filters["jurisdiction"] = jurisdiction

    if created_after is not None:
        filters["created_after"] = created_after

    if created_before is not None:
        filters["created_before"] = created_before

    if expires_after is not None:
        filters["expires_after"] = expires_after

    if expires_before is not None:
        filters["expires_before"] = expires_before

    queryset = filter_payment_provider_compliance_records(**filters)

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset.order_by("-created_at", "-id")


def get_all_payment_provider_compliance_records() -> QuerySet:
    """Return all compliance records using the optimized base queryset."""
    return get_payment_provider_compliance_record_queryset()