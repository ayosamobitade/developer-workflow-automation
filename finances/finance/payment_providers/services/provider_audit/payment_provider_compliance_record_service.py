from copy import deepcopy

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_compliance_record import (
    PaymentProviderComplianceRecord,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_compliance_record_selector import (
    filter_payment_provider_compliance_records,
    get_payment_provider_compliance_record,
    get_payment_provider_compliance_record_queryset,
)


_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "secret",
    "token",
    "private_key",
    "privatekey",
    "credential",
    "authorization",
    "card_number",
    "cardnumber",
    "cvv",
    "cvc",
    "pin",
    "account_number",
    "accountnumber",
)

_ALLOWED_STATUS_TRANSITIONS = {
    PaymentProviderComplianceRecord.Status.DRAFT: {
        PaymentProviderComplianceRecord.Status.PENDING,
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.PENDING: {
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.COMPLIANT,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.EXPIRED,
        PaymentProviderComplianceRecord.Status.SUSPENDED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.UNDER_REVIEW: {
        PaymentProviderComplianceRecord.Status.COMPLIANT,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
        PaymentProviderComplianceRecord.Status.EXPIRED,
        PaymentProviderComplianceRecord.Status.SUSPENDED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.COMPLIANT: {
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.EXPIRED,
        PaymentProviderComplianceRecord.Status.SUSPENDED,
        PaymentProviderComplianceRecord.Status.REVOKED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.NON_COMPLIANT: {
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
        PaymentProviderComplianceRecord.Status.COMPLIANT,
        PaymentProviderComplianceRecord.Status.EXPIRED,
        PaymentProviderComplianceRecord.Status.SUSPENDED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT: {
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.COMPLIANT,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
        PaymentProviderComplianceRecord.Status.EXPIRED,
        PaymentProviderComplianceRecord.Status.SUSPENDED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED: {
        PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.COMPLIANT,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.EXPIRED,
        PaymentProviderComplianceRecord.Status.SUSPENDED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS: {
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.COMPLIANT,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.EXPIRED,
        PaymentProviderComplianceRecord.Status.SUSPENDED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.EXPIRED: {
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.COMPLIANT,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.REVOKED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.SUSPENDED: {
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.COMPLIANT,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.REVOKED,
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.REVOKED: {
        PaymentProviderComplianceRecord.Status.CLOSED,
    },
    PaymentProviderComplianceRecord.Status.CLOSED: set(),
}


def _normalize_choice(value, field_name, allowed_values):
    if not isinstance(value, str):
        raise ValidationError({field_name: "A valid choice is required."})

    normalized = value.strip().upper()
    if normalized not in allowed_values:
        raise ValidationError({field_name: "Select a valid value."})

    return normalized


def _validate_json_structure(value, expected_type, field_name):
    if not isinstance(value, expected_type):
        expected = "array" if expected_type is list else "object"
        raise ValidationError(
            {field_name: f"This field must contain a valid JSON {expected}."}
        )


def _validate_sensitive_content(value, field_name):
    """
    Reject obviously sensitive keys in structured compliance information.

    This is a defensive check, not a substitute for securely storing evidence
    or reviewing free-form text before it is persisted.
    """
    if isinstance(value, dict):
        for key, nested_value in value.items():
            normalized_key = str(key).lower().replace("-", "_").replace(" ", "_")

            if any(fragment in normalized_key for fragment in _SENSITIVE_KEY_FRAGMENTS):
                raise ValidationError(
                    {
                        field_name: (
                            "Sensitive credentials or restricted financial "
                            "information must not be stored in this field."
                        )
                    }
                )

            _validate_sensitive_content(nested_value, field_name)

    elif isinstance(value, list):
        for item in value:
            _validate_sensitive_content(item, field_name)


def _validate_structured_fields(data):
    structured_fields = {
        "findings": list,
        "remediation_plan": dict,
        "evidence": list,
        "metadata": dict,
        "tags": list,
    }

    for field_name, expected_type in structured_fields.items():
        if field_name not in data:
            continue

        value = data[field_name]
        _validate_json_structure(value, expected_type, field_name)

        if field_name in {"findings", "remediation_plan", "evidence", "metadata"}:
            _validate_sensitive_content(value, field_name)


def _validate_record_data(data, *, instance=None):
    if not isinstance(data, dict):
        raise ValidationError("Record data must be provided as a dictionary.")

    data = deepcopy(data)

    choice_fields = {
        "record_type": PaymentProviderComplianceRecord.RecordType.values,
        "status": PaymentProviderComplianceRecord.Status.values,
        "severity": PaymentProviderComplianceRecord.Severity.values,
        "authority_type": PaymentProviderComplianceRecord.AuthorityType.values,
        "verification_status": (
            PaymentProviderComplianceRecord.VerificationStatus.values
        ),
    }

    for field_name, allowed_values in choice_fields.items():
        if field_name in data and data[field_name] is not None:
            data[field_name] = _normalize_choice(
                data[field_name],
                field_name,
                allowed_values,
            )

    _validate_structured_fields(data)

    if "title" in data:
        title = data["title"]
        if not isinstance(title, str) or not title.strip():
            raise ValidationError({"title": "A compliance record title is required."})
        data["title"] = title.strip()

    if instance is not None:
        for field_name in (
            "issued_at",
            "effective_at",
            "expires_at",
            "verified_at",
        ):
            if field_name in data and data[field_name] is not None:
                if not hasattr(data[field_name], "tzinfo"):
                    raise ValidationError(
                        {field_name: "A valid date and time is required."}
                    )

    return data


def _validate_and_save(record, *, update_fields=None):
    record.full_clean()

    if update_fields is None:
        record.save()
    else:
        fields = set(update_fields)
        fields.add("updated_at")
        record.save(update_fields=fields)

    return record


def _get_record_for_update(record_id):
    try:
        return (
            PaymentProviderComplianceRecord.objects.select_for_update()
            .select_related("payment_provider", "owner", "verified_by")
            .get(pk=record_id)
        )
    except (
        PaymentProviderComplianceRecord.DoesNotExist,
        ValueError,
        TypeError,
    ):
        return None


@transaction.atomic
def create_payment_provider_compliance_record(*, payment_provider, **data):
    """
    Create and validate a compliance record for a payment provider.

    Structured evidence and metadata are checked for obviously sensitive
    keys before persistence.
    """
    if payment_provider is None:
        raise ValidationError(
            {"payment_provider": "A payment provider is required."}
        )

    validated_data = _validate_record_data(data)
    record = PaymentProviderComplianceRecord(
        payment_provider=payment_provider,
        **validated_data,
    )

    return _validate_and_save(record)


@transaction.atomic
def update_payment_provider_compliance_record(record_id, **updates):
    """
    Update an existing compliance record.

    Only concrete model fields are accepted. The primary key, provider
    relationship, and automatically managed timestamps cannot be changed
    through this operation.
    """
    record = _get_record_for_update(record_id)
    if record is None:
        return None

    protected_fields = {
        "id",
        "pk",
        "payment_provider",
        "payment_provider_id",
        "created_at",
        "updated_at",
    }

    invalid_fields = set(updates) & protected_fields
    if invalid_fields:
        raise ValidationError(
            {
                field: "This field cannot be changed through this operation."
                for field in sorted(invalid_fields)
            }
        )

    model_fields = {
        field.name
        for field in PaymentProviderComplianceRecord._meta.concrete_fields
        if not field.primary_key and not field.auto_created
    }

    unknown_fields = set(updates) - model_fields
    if unknown_fields:
        raise ValidationError(
            {
                field: "Unknown or unsupported compliance record field."
                for field in sorted(unknown_fields)
            }
        )

    validated_updates = _validate_record_data(updates, instance=record)

    for field_name, value in validated_updates.items():
        setattr(record, field_name, value)

    return _validate_and_save(record)


@transaction.atomic
def delete_payment_provider_compliance_record(record_id):
    """Delete a compliance record by its primary key."""
    record = _get_record_for_update(record_id)
    if record is None:
        return False

    record.delete()
    return True


def get_payment_provider_compliance_record_details(record_id):
    """Retrieve a compliance record with its provider and user relationships."""
    return get_payment_provider_compliance_record(record_id)


def list_payment_provider_compliance_records(**filters):
    """Return compliance records matching supported selector filters."""
    return filter_payment_provider_compliance_records(**filters)


def _change_status(record_id, new_status, *, allowed_current_statuses=None):
    record = _get_record_for_update(record_id)
    if record is None:
        return None

    new_status = _normalize_choice(
        new_status,
        "status",
        PaymentProviderComplianceRecord.Status.values,
    )

    current_status = record.status

    if allowed_current_statuses is not None:
        allowed_current_statuses = {
            _normalize_choice(
                status,
                "status",
                PaymentProviderComplianceRecord.Status.values,
            )
            for status in allowed_current_statuses
        }

        if current_status not in allowed_current_statuses:
            raise ValidationError(
                {
                    "status": (
                        f"A record with status {current_status} cannot "
                        "perform this operation."
                    )
                }
            )

    if new_status == current_status:
        return record

    allowed_transitions = _ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
    if new_status not in allowed_transitions:
        raise ValidationError(
            {
                "status": (
                    f"Transition from {current_status} to {new_status} "
                    "is not permitted."
                )
            }
        )

    record.status = new_status
    return _validate_and_save(record, update_fields={"status"})


@transaction.atomic
def transition_payment_provider_compliance_record_status(record_id, status):
    """Apply a permitted compliance-status transition."""
    return _change_status(record_id, status)


@transaction.atomic
def mark_payment_provider_compliance_record_compliant(record_id):
    """Mark a record compliant when its current state permits the transition."""
    return _change_status(
        record_id,
        PaymentProviderComplianceRecord.Status.COMPLIANT,
    )


@transaction.atomic
def mark_payment_provider_compliance_record_non_compliant(record_id):
    """Mark a record non-compliant when its current state permits the transition."""
    return _change_status(
        record_id,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
    )


@transaction.atomic
def require_payment_provider_compliance_record_remediation(record_id):
    """Mark a record as requiring remediation."""
    return _change_status(
        record_id,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
    )


@transaction.atomic
def start_payment_provider_compliance_record_remediation(record_id):
    """Move a record into remediation in progress."""
    return _change_status(
        record_id,
        PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
    )


@transaction.atomic
def close_payment_provider_compliance_record(record_id):
    """Close a compliance record when its current state permits closure."""
    return _change_status(
        record_id,
        PaymentProviderComplianceRecord.Status.CLOSED,
    )


@transaction.atomic
def assign_payment_provider_compliance_record_owner(record_id, owner):
    """Assign or clear the user responsible for maintaining a record."""
    record = _get_record_for_update(record_id)
    if record is None:
        return None

    record.owner = owner
    return _validate_and_save(record, update_fields={"owner"})


@transaction.atomic
def verify_payment_provider_compliance_record(
    record_id,
    *,
    verified_by,
    verified_at=None,
):
    """
    Mark compliance evidence as verified.

    A verifier is required so that the verification has an accountable user.
    """
    if verified_by is None:
        raise ValidationError({"verified_by": "A verifier is required."})

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    record.verification_status = (
        PaymentProviderComplianceRecord.VerificationStatus.VERIFIED
    )
    record.verified_by = verified_by
    record.verified_at = verified_at or timezone.now()

    return _validate_and_save(
        record,
        update_fields={
            "verification_status",
            "verified_by",
            "verified_at",
        },
    )


@transaction.atomic
def update_payment_provider_compliance_record_verification(
    record_id,
    *,
    verification_status,
    verified_by=None,
    verified_at=None,
):
    """Update evidence verification status and its associated verification data."""
    record = _get_record_for_update(record_id)
    if record is None:
        return None

    verification_status = _normalize_choice(
        verification_status,
        "verification_status",
        PaymentProviderComplianceRecord.VerificationStatus.values,
    )

    record.verification_status = verification_status

    if verification_status == PaymentProviderComplianceRecord.VerificationStatus.VERIFIED:
        if verified_by is not None:
            record.verified_by = verified_by

        if record.verified_by is None:
            raise ValidationError(
                {"verified_by": "A verifier is required for verified evidence."}
            )

        record.verified_at = verified_at or timezone.now()
    else:
        record.verified_at = None
        if verified_by is not None:
            record.verified_by = verified_by

    return _validate_and_save(
        record,
        update_fields={
            "verification_status",
            "verified_by",
            "verified_at",
        },
    )


@transaction.atomic
def schedule_payment_provider_compliance_record_review(
    record_id,
    *,
    next_review_at,
    reviewed_by=None,
    reviewed_at=None,
):
    """
    Schedule the next review and optionally record when the current review
    took place.

    The model does not contain a reviewer relationship for ordinary reviews,
    so reviewed_by is intentionally not persisted.
    """
    if next_review_at is None:
        raise ValidationError(
            {"next_review_at": "A next review date is required."}
        )

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    record.next_review_at = next_review_at

    if reviewed_at is not None:
        record.last_reviewed_at = reviewed_at
    elif reviewed_by is not None:
        record.last_reviewed_at = timezone.now()

    return _validate_and_save(
        record,
        update_fields={"next_review_at", "last_reviewed_at"},
    )


@transaction.atomic
def record_payment_provider_compliance_review(
    record_id,
    *,
    reviewed_at=None,
    next_review_at=None,
    status=None,
    notes=None,
):
    """Record a completed review and optionally update its status and notes."""
    record = _get_record_for_update(record_id)
    if record is None:
        return None

    reviewed_at = reviewed_at or timezone.now()
    record.last_reviewed_at = reviewed_at

    if next_review_at is not None:
        record.next_review_at = next_review_at

    if status is not None:
        new_status = _normalize_choice(
            status,
            "status",
            PaymentProviderComplianceRecord.Status.values,
        )

        if new_status != record.status:
            allowed = _ALLOWED_STATUS_TRANSITIONS.get(record.status, set())
            if new_status not in allowed:
                raise ValidationError(
                    {
                        "status": (
                            f"Transition from {record.status} to "
                            f"{new_status} is not permitted."
                        )
                    }
                )

        record.status = new_status

    if notes is not None:
        if not isinstance(notes, str):
            raise ValidationError({"notes": "Notes must be text."})
        record.notes = notes

    return _validate_and_save(
        record,
        update_fields={
            "last_reviewed_at",
            "next_review_at",
            "status",
            "notes",
        },
    )


@transaction.atomic
def update_payment_provider_compliance_record_remediation_plan(
    record_id,
    remediation_plan,
):
    """Replace a record's remediation plan with a validated JSON object."""
    _validate_json_structure(remediation_plan, dict, "remediation_plan")
    _validate_sensitive_content(remediation_plan, "remediation_plan")

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    record.remediation_plan = deepcopy(remediation_plan)
    return _validate_and_save(record, update_fields={"remediation_plan"})


@transaction.atomic
def add_payment_provider_compliance_record_finding(record_id, finding):
    """Append a structured finding to a compliance record."""
    if not isinstance(finding, dict):
        raise ValidationError({"findings": "Each finding must be a JSON object."})

    _validate_sensitive_content(finding, "findings")

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    findings = deepcopy(record.findings)
    if not isinstance(findings, list):
        raise ValidationError({"findings": "Existing findings must be a JSON array."})

    findings.append(deepcopy(finding))
    record.findings = findings

    return _validate_and_save(record, update_fields={"findings"})


@transaction.atomic
def replace_payment_provider_compliance_record_findings(record_id, findings):
    """Replace all findings after validating their JSON structure."""
    _validate_json_structure(findings, list, "findings")
    _validate_sensitive_content(findings, "findings")

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    record.findings = deepcopy(findings)
    return _validate_and_save(record, update_fields={"findings"})


@transaction.atomic
def add_payment_provider_compliance_record_evidence(record_id, evidence):
    """
    Append a sanitized evidence reference.

    Evidence should refer to securely managed documents rather than contain
    raw document contents, credentials, or restricted financial information.
    """
    if not isinstance(evidence, dict):
        raise ValidationError({"evidence": "Each evidence item must be a JSON object."})

    _validate_sensitive_content(evidence, "evidence")

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    evidence_items = deepcopy(record.evidence)
    if not isinstance(evidence_items, list):
        raise ValidationError({"evidence": "Existing evidence must be a JSON array."})

    evidence_items.append(deepcopy(evidence))
    record.evidence = evidence_items

    return _validate_and_save(record, update_fields={"evidence"})


@transaction.atomic
def replace_payment_provider_compliance_record_evidence(record_id, evidence):
    """Replace evidence references after validating their structure."""
    _validate_json_structure(evidence, list, "evidence")
    _validate_sensitive_content(evidence, "evidence")

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    record.evidence = deepcopy(evidence)
    return _validate_and_save(record, update_fields={"evidence"})


@transaction.atomic
def update_payment_provider_compliance_record_metadata(record_id, metadata):
    """Replace non-sensitive integration and compliance metadata."""
    _validate_json_structure(metadata, dict, "metadata")
    _validate_sensitive_content(metadata, "metadata")

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    record.metadata = deepcopy(metadata)
    return _validate_and_save(record, update_fields={"metadata"})


@transaction.atomic
def add_payment_provider_compliance_record_tag(record_id, tag):
    """Add a non-sensitive organizational tag without creating duplicates."""
    if not isinstance(tag, str) or not tag.strip():
        raise ValidationError({"tags": "A non-empty tag is required."})

    normalized_tag = tag.strip()

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    tags = deepcopy(record.tags)
    if not isinstance(tags, list):
        raise ValidationError({"tags": "Existing tags must be a JSON array."})

    if not any(
        isinstance(existing, str)
        and existing.casefold() == normalized_tag.casefold()
        for existing in tags
    ):
        tags.append(normalized_tag)

    record.tags = tags
    return _validate_and_save(record, update_fields={"tags"})


@transaction.atomic
def remove_payment_provider_compliance_record_tag(record_id, tag):
    """Remove a tag using a case-insensitive comparison."""
    if not isinstance(tag, str):
        raise ValidationError({"tags": "A valid tag is required."})

    record = _get_record_for_update(record_id)
    if record is None:
        return None

    tags = deepcopy(record.tags)
    if not isinstance(tags, list):
        raise ValidationError({"tags": "Existing tags must be a JSON array."})

    record.tags = [
        existing
        for existing in tags
        if not (
            isinstance(existing, str)
            and existing.casefold() == tag.strip().casefold()
        )
    ]

    return _validate_and_save(record, update_fields={"tags"})


def list_payment_provider_compliance_records_for_provider(payment_provider):
    """List all compliance records associated with a provider."""
    return get_payment_provider_compliance_record_queryset().filter(
        payment_provider=payment_provider
    )


def list_payment_provider_compliance_records_due_for_review(
    *,
    payment_provider=None,
    at=None,
):
    """List records whose review date is due or overdue."""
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


def list_payment_provider_compliance_records_expiring_soon(
    *,
    payment_provider=None,
    days=30,
    at=None,
):
    """List records expiring within the specified number of days."""
    if not isinstance(days, int) or days < 0:
        raise ValidationError({"days": "Days must be a non-negative integer."})

    at = at or timezone.now()

    queryset = get_payment_provider_compliance_record_queryset().filter(
        expires_at__isnull=False,
        expires_at__gte=at,
        expires_at__lte=at + timezone.timedelta(days=days),
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_compliance_records_expired(
    *,
    payment_provider=None,
    at=None,
):
    """List records whose expiry date has passed."""
    at = at or timezone.now()

    queryset = get_payment_provider_compliance_record_queryset().filter(
        expires_at__isnull=False,
        expires_at__lt=at,
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_compliance_records_requiring_remediation(
    *,
    payment_provider=None,
):
    """List records requiring or undergoing remediation."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        status__in=[
            PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
            PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_non_compliant_compliance_records(
    *,
    payment_provider=None,
):
    """List non-compliant and partially compliant records."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        status__in=[
            PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
            PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_critical_compliance_records(
    *,
    payment_provider=None,
):
    """List compliance records with critical severity."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        severity=PaymentProviderComplianceRecord.Severity.CRITICAL
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def list_payment_provider_unverified_compliance_records(
    *,
    payment_provider=None,
):
    """List records awaiting evidence verification."""
    queryset = get_payment_provider_compliance_record_queryset().filter(
        verification_status__in=[
            PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED,
            PaymentProviderComplianceRecord.VerificationStatus.PENDING,
        ]
    )

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset


def count_payment_provider_compliance_records(
    *,
    payment_provider=None,
    **filters,
):
    """Count records matching the supported selector filters."""
    queryset = filter_payment_provider_compliance_records(**filters)

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    return queryset.count()


def get_payment_provider_compliance_record_statistics(
    *,
    payment_provider=None,
    at=None,
    expiring_within_days=30,
):
    """
    Return compliance-record totals and grouped statistics for a provider
    or across all providers.
    """
    from django.db.models import Count

    if not isinstance(expiring_within_days, int) or expiring_within_days < 0:
        raise ValidationError(
            {
                "expiring_within_days": (
                    "The expiry window must be a non-negative integer."
                )
            }
        )

    queryset = PaymentProviderComplianceRecord.objects.all()

    if payment_provider is not None:
        queryset = queryset.filter(payment_provider=payment_provider)

    at = at or timezone.now()
    expiry_limit = at + timezone.timedelta(days=expiring_within_days)

    def grouped_counts(field_name):
        return {
            item[field_name]: item["total"]
            for item in queryset.values(field_name).annotate(
                total=Count("id")
            )
        }

    review_statuses = [
        PaymentProviderComplianceRecord.Status.PENDING,
        PaymentProviderComplianceRecord.Status.UNDER_REVIEW,
        PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
        PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
        PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
        PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
    ]

    return {
        "total": queryset.count(),
        "by_record_type": grouped_counts("record_type"),
        "by_status": grouped_counts("status"),
        "by_severity": grouped_counts("severity"),
        "by_authority_type": grouped_counts("authority_type"),
        "by_verification_status": grouped_counts("verification_status"),
        "compliant": queryset.filter(
            status=PaymentProviderComplianceRecord.Status.COMPLIANT
        ).count(),
        "non_compliant": queryset.filter(
            status__in=[
                PaymentProviderComplianceRecord.Status.NON_COMPLIANT,
                PaymentProviderComplianceRecord.Status.PARTIALLY_COMPLIANT,
            ]
        ).count(),
        "requiring_remediation": queryset.filter(
            status__in=[
                PaymentProviderComplianceRecord.Status.REMEDIATION_REQUIRED,
                PaymentProviderComplianceRecord.Status.REMEDIATION_IN_PROGRESS,
            ]
        ).count(),
        "expired": queryset.filter(
            expires_at__isnull=False,
            expires_at__lt=at,
        ).count(),
        "expiring_soon": queryset.filter(
            expires_at__isnull=False,
            expires_at__gte=at,
            expires_at__lte=expiry_limit,
        ).count(),
        "review_due": queryset.filter(
            next_review_at__isnull=False,
            next_review_at__lte=at,
            status__in=review_statuses,
        ).count(),
        "critical": queryset.filter(
            severity=PaymentProviderComplianceRecord.Severity.CRITICAL
        ).count(),
        "unverified": queryset.filter(
            verification_status__in=[
                PaymentProviderComplianceRecord.VerificationStatus.NOT_VERIFIED,
                PaymentProviderComplianceRecord.VerificationStatus.PENDING,
            ]
        ).count(),
        "failed_verification": queryset.filter(
            verification_status=(
                PaymentProviderComplianceRecord.VerificationStatus.FAILED
            )
        ).count(),
    }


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
):
    """
    Return a lazy queryset for compliance-record export.

    The caller is responsible for choosing an appropriate export format and
    ensuring that exported information is authorized for its recipient.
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


def get_all_payment_provider_compliance_records():
    """Return all compliance records using the optimized base queryset."""
    return get_payment_provider_compliance_record_queryset()