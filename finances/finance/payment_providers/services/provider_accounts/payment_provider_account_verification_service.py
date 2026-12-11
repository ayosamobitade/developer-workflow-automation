from typing import Any, Optional
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_verification import (
    PaymentProviderAccountVerification,
)
from core.finance.payment_providers.selectors.provider_accounts.payment_provider_account_verification_selector import (
    get_payment_provider_account_verification_by_id_or_raise,
    get_payment_provider_account_verification_for_account,
    get_payment_provider_account_verifications,
)


Verification = PaymentProviderAccountVerification


TERMINAL_STATUSES = {
    Verification.Status.APPROVED,
    Verification.Status.REJECTED,
    Verification.Status.EXPIRED,
    Verification.Status.CANCELLED,
    Verification.Status.FAILED,
}


def _get_verification(
    verification_or_id,
    *,
    account=None,
    for_update: bool = False,
) -> Verification:
    """
    Resolve a verification instance or UUID.

    When an account is supplied, the verification must belong to that account.
    The optional row lock is intended for lifecycle operations that must not
    race with another status transition.
    """
    if isinstance(verification_or_id, Verification):
        verification_id = verification_or_id.pk
    else:
        verification_id = verification_or_id

    queryset = get_payment_provider_account_verifications()

    if for_update:
        queryset = queryset.select_for_update()

    if account is not None:
        verification = queryset.filter(
            payment_provider_account=account,
            pk=verification_id,
        ).first()

        if verification is None:
            raise Verification.DoesNotExist(
                "The requested verification does not belong to this account."
            )

        return verification

    return queryset.get(pk=verification_id)


def _validate_status_transition(
    verification: Verification,
    *,
    allowed_statuses: set,
) -> None:
    """Prevent lifecycle operations on records in an unexpected state."""
    if verification.status not in allowed_statuses:
        raise ValidationError(
            {
                "status": (
                    f"This operation is not allowed when verification status "
                    f"is '{verification.status}'."
                )
            }
        )


def _save_verification(
    verification: Verification,
    *,
    update_fields: Optional[set] = None,
) -> Verification:
    """
    Persist a verification through its model validation.

    Include updated_at explicitly when update_fields is supplied because the
    model uses auto_now for that field.
    """
    if update_fields is None:
        verification.save()
        return verification

    fields = set(update_fields)
    fields.add("updated_at")
    verification.save(update_fields=fields)
    return verification


@transaction.atomic
def create_payment_provider_account_verification(
    *,
    payment_provider_account,
    verification_type: str,
    verification_method: str = Verification.VerificationMethod.PROVIDER_API,
    initiated_by: str = Verification.InitiatedBy.SYSTEM,
    requested_by=None,
    external_reference: str = "",
    provider_reference: str = "",
    title: str = "",
    description: str = "",
    evidence_reference: str = "",
    evidence_references: Optional[list] = None,
    result: Optional[dict] = None,
    metadata: Optional[dict] = None,
    requested_at=None,
    expires_at=None,
) -> Verification:
    """
    Create a verification request for a payment provider account.

    A new record is created for each verification attempt. Existing
    verification history is retained.
    """
    verification = Verification(
        payment_provider_account=payment_provider_account,
        verification_type=verification_type,
        verification_method=verification_method,
        status=Verification.Status.PENDING,
        initiated_by=initiated_by,
        requested_by=requested_by,
        external_reference=external_reference,
        provider_reference=provider_reference,
        title=title,
        description=description,
        evidence_reference=evidence_reference,
        evidence_references=(
            evidence_references if evidence_references is not None else []
        ),
        result=result if result is not None else {},
        metadata=metadata if metadata is not None else {},
        requested_at=requested_at or timezone.now(),
        expires_at=expires_at,
    )

    verification.save()
    return verification


@transaction.atomic
def start_payment_provider_account_verification(
    verification_or_id,
    *,
    started_at=None,
    provider_reference: Optional[str] = None,
    external_reference: Optional[str] = None,
    metadata: Optional[dict] = None,
    account=None,
) -> Verification:
    """
    Move a pending or information-requested verification into processing.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    _validate_status_transition(
        verification,
        allowed_statuses={
            Verification.Status.PENDING,
            Verification.Status.REQUIRES_INFORMATION,
        },
    )

    now = started_at or timezone.now()

    if verification.expires_at and verification.expires_at <= now:
        raise ValidationError(
            {"status": "An expired verification cannot be started."}
        )

    verification.status = Verification.Status.IN_PROGRESS
    verification.started_at = now
    verification.completed_at = None
    verification.rejection_reason = ""
    verification.failure_reason = ""
    verification.information_requested = ""

    if provider_reference is not None:
        verification.provider_reference = provider_reference

    if external_reference is not None:
        verification.external_reference = external_reference

    if metadata is not None:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )
        verification.metadata = {
            **(verification.metadata or {}),
            **metadata,
        }

    return _save_verification(
        verification,
        update_fields={
            "status",
            "started_at",
            "completed_at",
            "rejection_reason",
            "failure_reason",
            "information_requested",
            "provider_reference",
            "external_reference",
            "metadata",
        },
    )


@transaction.atomic
def request_additional_payment_provider_account_verification_information(
    verification_or_id,
    *,
    information_requested: str,
    reviewed_by=None,
    account=None,
    result: Optional[dict] = None,
) -> Verification:
    """
    Pause verification processing while additional information is obtained.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    _validate_status_transition(
        verification,
        allowed_statuses={
            Verification.Status.PENDING,
            Verification.Status.IN_PROGRESS,
        },
    )

    information_requested = (information_requested or "").strip()

    if not information_requested:
        raise ValidationError(
            {
                "information_requested": (
                    "Specify the additional information required."
                )
            }
        )

    verification.status = Verification.Status.REQUIRES_INFORMATION
    verification.information_requested = information_requested
    verification.completed_at = None

    if reviewed_by is not None:
        verification.reviewed_by = reviewed_by

    if result is not None:
        if not isinstance(result, dict):
            raise ValidationError(
                {"result": "The verification result must be a JSON object."}
            )
        verification.result = {
            **(verification.result or {}),
            **result,
        }

    return _save_verification(
        verification,
        update_fields={
            "status",
            "information_requested",
            "completed_at",
            "reviewed_by",
            "result",
        },
    )


@transaction.atomic
def approve_payment_provider_account_verification(
    verification_or_id,
    *,
    reviewed_by=None,
    completed_at=None,
    result: Optional[dict] = None,
    metadata: Optional[dict] = None,
    provider_reference: Optional[str] = None,
    account=None,
) -> Verification:
    """
    Approve a verification and record its completion details.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    _validate_status_transition(
        verification,
        allowed_statuses={
            Verification.Status.PENDING,
            Verification.Status.IN_PROGRESS,
            Verification.Status.REQUIRES_INFORMATION,
        },
    )

    completion_time = completed_at or timezone.now()

    if verification.expires_at and verification.expires_at <= completion_time:
        raise ValidationError(
            {"status": "An expired verification cannot be approved."}
        )

    verification.status = Verification.Status.APPROVED
    verification.completed_at = completion_time
    verification.rejection_reason = ""
    verification.failure_reason = ""
    verification.information_requested = ""

    if reviewed_by is not None:
        verification.reviewed_by = reviewed_by

    if result is not None:
        if not isinstance(result, dict):
            raise ValidationError(
                {"result": "The verification result must be a JSON object."}
            )
        verification.result = {
            **(verification.result or {}),
            **result,
        }

    if metadata is not None:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )
        verification.metadata = {
            **(verification.metadata or {}),
            **metadata,
        }

    if provider_reference is not None:
        verification.provider_reference = provider_reference

    return _save_verification(
        verification,
        update_fields={
            "status",
            "completed_at",
            "rejection_reason",
            "failure_reason",
            "information_requested",
            "reviewed_by",
            "result",
            "metadata",
            "provider_reference",
        },
    )


@transaction.atomic
def reject_payment_provider_account_verification(
    verification_or_id,
    *,
    rejection_reason: str,
    reviewed_by=None,
    completed_at=None,
    result: Optional[dict] = None,
    account=None,
) -> Verification:
    """
    Reject a verification and record the reason for the decision.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    _validate_status_transition(
        verification,
        allowed_statuses={
            Verification.Status.PENDING,
            Verification.Status.IN_PROGRESS,
            Verification.Status.REQUIRES_INFORMATION,
        },
    )

    rejection_reason = (rejection_reason or "").strip()

    if not rejection_reason:
        raise ValidationError(
            {
                "rejection_reason": (
                    "A rejection reason is required for rejected verifications."
                )
            }
        )

    verification.status = Verification.Status.REJECTED
    verification.rejection_reason = rejection_reason
    verification.completed_at = completed_at or timezone.now()
    verification.failure_reason = ""
    verification.information_requested = ""

    if reviewed_by is not None:
        verification.reviewed_by = reviewed_by

    if result is not None:
        if not isinstance(result, dict):
            raise ValidationError(
                {"result": "The verification result must be a JSON object."}
            )
        verification.result = {
            **(verification.result or {}),
            **result,
        }

    return _save_verification(
        verification,
        update_fields={
            "status",
            "rejection_reason",
            "completed_at",
            "failure_reason",
            "information_requested",
            "reviewed_by",
            "result",
        },
    )


@transaction.atomic
def expire_payment_provider_account_verification(
    verification_or_id,
    *,
    completed_at=None,
    reviewed_by=None,
    account=None,
) -> Verification:
    """
    Mark a verification as expired.

    The verification must have an expiration timestamp that has passed at the
    supplied completion time.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    _validate_status_transition(
        verification,
        allowed_statuses={
            Verification.Status.PENDING,
            Verification.Status.IN_PROGRESS,
            Verification.Status.REQUIRES_INFORMATION,
        },
    )

    completion_time = completed_at or timezone.now()

    if verification.expires_at is None:
        raise ValidationError(
            {"expires_at": "A verification without an expiration cannot expire."}
        )

    if verification.expires_at > completion_time:
        raise ValidationError(
            {"expires_at": "The verification has not reached its expiration time."}
        )

    verification.status = Verification.Status.EXPIRED
    verification.completed_at = completion_time
    verification.information_requested = ""

    if reviewed_by is not None:
        verification.reviewed_by = reviewed_by

    return _save_verification(
        verification,
        update_fields={
            "status",
            "completed_at",
            "information_requested",
            "reviewed_by",
        },
    )


@transaction.atomic
def cancel_payment_provider_account_verification(
    verification_or_id,
    *,
    completed_at=None,
    reviewed_by=None,
    metadata: Optional[dict] = None,
    account=None,
) -> Verification:
    """
    Cancel a verification that has not reached a terminal state.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    _validate_status_transition(
        verification,
        allowed_statuses={
            Verification.Status.PENDING,
            Verification.Status.IN_PROGRESS,
            Verification.Status.REQUIRES_INFORMATION,
        },
    )

    verification.status = Verification.Status.CANCELLED
    verification.completed_at = completed_at or timezone.now()
    verification.information_requested = ""

    if reviewed_by is not None:
        verification.reviewed_by = reviewed_by

    if metadata is not None:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )
        verification.metadata = {
            **(verification.metadata or {}),
            **metadata,
        }

    return _save_verification(
        verification,
        update_fields={
            "status",
            "completed_at",
            "information_requested",
            "reviewed_by",
            "metadata",
        },
    )


@transaction.atomic
def fail_payment_provider_account_verification(
    verification_or_id,
    *,
    failure_reason: str,
    completed_at=None,
    reviewed_by=None,
    result: Optional[dict] = None,
    metadata: Optional[dict] = None,
    account=None,
) -> Verification:
    """
    Mark a verification as failed because of a technical or operational issue.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    _validate_status_transition(
        verification,
        allowed_statuses={
            Verification.Status.PENDING,
            Verification.Status.IN_PROGRESS,
            Verification.Status.REQUIRES_INFORMATION,
        },
    )

    failure_reason = (failure_reason or "").strip()

    if not failure_reason:
        raise ValidationError(
            {
                "failure_reason": (
                    "A failure reason is required for failed verifications."
                )
            }
        )

    verification.status = Verification.Status.FAILED
    verification.failure_reason = failure_reason
    verification.completed_at = completed_at or timezone.now()
    verification.information_requested = ""

    if reviewed_by is not None:
        verification.reviewed_by = reviewed_by

    if result is not None:
        if not isinstance(result, dict):
            raise ValidationError(
                {"result": "The verification result must be a JSON object."}
            )
        verification.result = {
            **(verification.result or {}),
            **result,
        }

    if metadata is not None:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )
        verification.metadata = {
            **(verification.metadata or {}),
            **metadata,
        }

    return _save_verification(
        verification,
        update_fields={
            "status",
            "failure_reason",
            "completed_at",
            "information_requested",
            "reviewed_by",
            "result",
            "metadata",
        },
    )


@transaction.atomic
def add_payment_provider_account_verification_evidence(
    verification_or_id,
    *,
    evidence_reference: Optional[str] = None,
    evidence_references: Optional[list] = None,
    replace: bool = False,
    account=None,
) -> Verification:
    """
    Add secure evidence references to a verification.

    Only references to securely managed evidence should be stored. Document
    contents, credentials, API secrets, and access tokens must not be supplied.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    if verification.status in TERMINAL_STATUSES:
        raise ValidationError(
            {"status": "Evidence cannot be changed after verification completes."}
        )

    if evidence_reference is not None:
        evidence_reference = evidence_reference.strip()

        if replace or not verification.evidence_reference:
            verification.evidence_reference = evidence_reference
        elif evidence_reference:
            verification.evidence_reference = evidence_reference

    if evidence_references is not None:
        if not isinstance(evidence_references, list):
            raise ValidationError(
                {"evidence_references": "Evidence references must be a JSON list."}
            )

        if replace:
            verification.evidence_references = list(evidence_references)
        else:
            verification.evidence_references = [
                *(verification.evidence_references or []),
                *evidence_references,
            ]

    return _save_verification(
        verification,
        update_fields={
            "evidence_reference",
            "evidence_references",
        },
    )


@transaction.atomic
def update_payment_provider_account_verification_details(
    verification_or_id,
    *,
    title: Optional[str] = None,
    description: Optional[str] = None,
    verification_method: Optional[str] = None,
    provider_reference: Optional[str] = None,
    external_reference: Optional[str] = None,
    metadata: Optional[dict] = None,
    account=None,
) -> Verification:
    """
    Update editable descriptive and provider-reference information.

    Lifecycle status and completion fields are intentionally excluded from
    this operation; use the dedicated lifecycle services for those changes.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    if verification.status in TERMINAL_STATUSES:
        raise ValidationError(
            {"status": "A completed verification cannot be edited."}
        )

    update_fields = set()

    values = {
        "title": title,
        "description": description,
        "verification_method": verification_method,
        "provider_reference": provider_reference,
        "external_reference": external_reference,
    }

    for field, value in values.items():
        if value is not None:
            setattr(verification, field, value)
            update_fields.add(field)

    if metadata is not None:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )

        verification.metadata = {
            **(verification.metadata or {}),
            **metadata,
        }
        update_fields.add("metadata")

    if not update_fields:
        return verification

    return _save_verification(
        verification,
        update_fields=update_fields,
    )


@transaction.atomic
def update_payment_provider_account_verification_result(
    verification_or_id,
    *,
    result: dict,
    merge: bool = True,
    account=None,
) -> Verification:
    """
    Update the structured, non-sensitive result of a verification.

    Result updates are allowed after completion so provider callbacks and
    reconciliation processes can attach additional non-sensitive outcome data.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    if not isinstance(result, dict):
        raise ValidationError(
            {"result": "The verification result must be a JSON object."}
        )

    if merge:
        verification.result = {
            **(verification.result or {}),
            **result,
        }
    else:
        verification.result = result

    return _save_verification(
        verification,
        update_fields={"result"},
    )


@transaction.atomic
def update_payment_provider_account_verification_metadata(
    verification_or_id,
    *,
    metadata: dict,
    merge: bool = True,
    account=None,
) -> Verification:
    """
    Update non-sensitive metadata associated with a verification.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )

    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Metadata must be a JSON object."}
        )

    if merge:
        verification.metadata = {
            **(verification.metadata or {}),
            **metadata,
        }
    else:
        verification.metadata = metadata

    return _save_verification(
        verification,
        update_fields={"metadata"},
    )


def get_payment_provider_account_verification_service_record(
    verification_id: UUID,
    *,
    account=None,
) -> Optional[Verification]:
    """
    Retrieve a verification, optionally scoped to its payment provider account.
    """
    if account is not None:
        return get_payment_provider_account_verification_for_account(
            account,
            verification_id,
        )

    return get_payment_provider_account_verifications().filter(
        pk=verification_id
    ).first()


def get_payment_provider_account_verification_service_record_or_raise(
    verification_id: UUID,
    *,
    account=None,
) -> Verification:
    """
    Retrieve a verification or raise DoesNotExist when it cannot be found.
    """
    if account is not None:
        verification = get_payment_provider_account_verification_for_account(
            account,
            verification_id,
        )

        if verification is None:
            raise Verification.DoesNotExist(
                "The requested payment provider account verification does not exist."
            )

        return verification

    return get_payment_provider_account_verification_by_id_or_raise(
        verification_id
    )


def list_payment_provider_account_verifications(
    *,
    account=None,
    account_id: Optional[UUID] = None,
    verification_type: Optional[str] = None,
    status: Optional[str] = None,
    verification_method: Optional[str] = None,
    initiated_by: Optional[str] = None,
    requested_by=None,
    requested_by_id: Optional[UUID] = None,
    reviewed_by=None,
    reviewed_by_id: Optional[UUID] = None,
    external_reference: Optional[str] = None,
    provider_reference: Optional[str] = None,
    is_terminal: Optional[bool] = None,
    is_expired: Optional[bool] = None,
    requested_from=None,
    requested_to=None,
    completed_from=None,
    completed_to=None,
    expires_before=None,
    expires_after=None,
    search: Optional[str] = None,
    queryset=None,
):
    """
    Return verification records using the supplied selector filters.
    """
    return get_payment_provider_account_verifications(
        account=account,
        account_id=account_id,
        verification_type=verification_type,
        status=status,
        verification_method=verification_method,
        initiated_by=initiated_by,
        requested_by=requested_by,
        requested_by_id=requested_by_id,
        reviewed_by=reviewed_by,
        reviewed_by_id=reviewed_by_id,
        external_reference=external_reference,
        provider_reference=provider_reference,
        is_terminal=is_terminal,
        is_expired=is_expired,
        requested_from=requested_from,
        requested_to=requested_to,
        completed_from=completed_from,
        completed_to=completed_to,
        expires_before=expires_before,
        expires_after=expires_after,
        search=search,
        queryset=queryset,
    )


@transaction.atomic
def delete_payment_provider_account_verification(
    verification_or_id,
    *,
    account=None,
) -> None:
    """
    Delete a verification record.

    Deletion is explicit because verification records form part of the
    account's verification history.
    """
    verification = _get_verification(
        verification_or_id,
        account=account,
        for_update=True,
    )
    verification.delete()


def get_latest_payment_provider_account_verification_for_service(
    account,
    *,
    verification_type: Optional[str] = None,
    status: Optional[str] = None,
) -> Optional[Verification]:
    """Return the latest verification for an account, optionally filtered."""
    queryset = get_payment_provider_account_verifications(account=account)

    if verification_type:
        queryset = queryset.filter(verification_type=verification_type)

    if status:
        queryset = queryset.filter(status=status)

    return queryset.first()