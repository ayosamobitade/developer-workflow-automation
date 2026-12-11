from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_signature import (
    PaymentProviderWebhookSignature,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_signature_selector import (
    get_signature_by_id_or_raise,
    get_signatures,
)


def _get_signature_for_update(
    signature_id: UUID | str,
    *,
    include_inactive: bool = False,
) -> PaymentProviderWebhookSignature:
    """
    Retrieve and lock a signature record before changing its state.

    The record is locked without joining nullable relationships so the query
    remains compatible with databases that restrict SELECT FOR UPDATE across
    outer joins.
    """
    queryset = PaymentProviderWebhookSignature.objects.select_for_update()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.get(pk=signature_id)


def _validate_signature_data(
    data: dict[str, Any],
) -> dict[str, Any]:
    """Validate that service input is a mapping."""
    if not isinstance(data, dict):
        raise ValidationError("Signature data must be a dictionary.")

    return data


@transaction.atomic
def create_signature(
    *,
    endpoint,
    event=None,
    algorithm: str = PaymentProviderWebhookSignature.Algorithm.HMAC_SHA256,
    signature_header: str = "",
    signature_value_hash: str = "",
    payload_hash: str = "",
    signed_at=None,
    key_identifier: str = "",
    verification_duration_ms: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderWebhookSignature:
    """
    Create a webhook signature verification record.

    Only signature hashes and non-sensitive metadata are accepted. Raw
    signature values and signing secrets must never be persisted here.
    """
    if metadata is not None and not isinstance(metadata, dict):
        raise ValidationError({"metadata": "Metadata must be a dictionary."})

    signature = PaymentProviderWebhookSignature(
        endpoint=endpoint,
        event=event,
        algorithm=algorithm,
        verification_status=PaymentProviderWebhookSignature.VerificationStatus.PENDING,
        signature_header=signature_header,
        signature_value_hash=signature_value_hash,
        payload_hash=payload_hash,
        signed_at=signed_at,
        key_identifier=key_identifier,
        verification_duration_ms=verification_duration_ms,
        metadata=metadata if metadata is not None else {},
    )
    signature.full_clean()
    signature.save()

    return signature


def get_signature(
    signature_id: UUID | str,
    *,
    include_inactive: bool = False,
) -> PaymentProviderWebhookSignature:
    """Retrieve a signature by ID."""
    return get_signature_by_id_or_raise(
        signature_id,
        include_inactive=include_inactive,
    )


def list_signatures(
    *,
    endpoint_id: UUID | str | None = None,
    event_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    provider_account_id: UUID | str | None = None,
    algorithm: str | None = None,
    verification_status: str | None = None,
    is_active: bool | None = None,
    key_identifier: str | None = None,
    payload_hash: str | None = None,
    signature_value_hash: str | None = None,
    signed_after=None,
    signed_before=None,
    verified_after=None,
    verified_before=None,
    created_after=None,
    created_before=None,
    include_inactive: bool = False,
):
    """Return signatures matching the supplied filters."""
    return get_signatures(
        endpoint_id=endpoint_id,
        event_id=event_id,
        provider_id=provider_id,
        provider_account_id=provider_account_id,
        algorithm=algorithm,
        verification_status=verification_status,
        is_active=is_active,
        key_identifier=key_identifier,
        payload_hash=payload_hash,
        signature_value_hash=signature_value_hash,
        signed_after=signed_after,
        signed_before=signed_before,
        verified_after=verified_after,
        verified_before=verified_before,
        created_after=created_after,
        created_before=created_before,
        include_inactive=include_inactive,
    )


@transaction.atomic
def update_signature(
    signature_id: UUID | str,
    *,
    data: dict[str, Any],
) -> PaymentProviderWebhookSignature:
    """
    Update editable signature metadata.

    Verification outcome and lifecycle fields are deliberately excluded.
    Use the dedicated state-transition services for those changes.
    """
    data = _validate_signature_data(data)
    signature = _get_signature_for_update(signature_id)

    allowed_fields = {
        "endpoint",
        "event",
        "algorithm",
        "signature_header",
        "signature_value_hash",
        "payload_hash",
        "signed_at",
        "key_identifier",
        "verification_duration_ms",
        "metadata",
    }

    unsupported_fields = set(data) - allowed_fields
    if unsupported_fields:
        raise ValidationError(
            {
                field: "This field cannot be updated through this service."
                for field in sorted(unsupported_fields)
            }
        )

    if "metadata" in data and not isinstance(data["metadata"], dict):
        raise ValidationError({"metadata": "Metadata must be a dictionary."})

    for field, value in data.items():
        setattr(signature, field, value)

    signature.full_clean()
    signature.save()

    return signature


@transaction.atomic
def mark_signature_verified(
    signature_id: UUID | str,
    *,
    verified_at=None,
) -> PaymentProviderWebhookSignature:
    """Record successful verification for an active signature."""
    signature = _get_signature_for_update(signature_id)

    if signature.verification_status == PaymentProviderWebhookSignature.VerificationStatus.VERIFIED:
        return signature

    signature.mark_verified(
        verified_at=verified_at or timezone.now(),
        save=False,
    )
    signature.full_clean()
    signature.save()

    return signature


@transaction.atomic
def mark_signature_failed(
    signature_id: UUID | str,
    *,
    error_code: str = "",
    error_message: str = "",
) -> PaymentProviderWebhookSignature:
    """Record a failed signature verification."""
    if not error_code and not error_message:
        raise ValidationError(
            "At least one verification error detail must be provided."
        )

    signature = _get_signature_for_update(signature_id)
    signature.mark_failed(
        error_code=error_code,
        error_message=error_message,
        save=False,
    )
    signature.full_clean()
    signature.save()

    return signature


@transaction.atomic
def mark_signature_skipped(
    signature_id: UUID | str,
) -> PaymentProviderWebhookSignature:
    """Record that verification was intentionally skipped."""
    signature = _get_signature_for_update(signature_id)
    signature.mark_skipped(save=False)
    signature.full_clean()
    signature.save()

    return signature


@transaction.atomic
def reset_signature_verification(
    signature_id: UUID | str,
) -> PaymentProviderWebhookSignature:
    """Reset a signature verification record to pending."""
    signature = _get_signature_for_update(signature_id)
    signature.reset_verification(save=False)
    signature.full_clean()
    signature.save()

    return signature


@transaction.atomic
def deactivate_signature(
    signature_id: UUID | str,
) -> PaymentProviderWebhookSignature:
    """Deactivate an active signature record."""
    signature = _get_signature_for_update(signature_id)
    signature.deactivate(save=False)
    signature.full_clean()
    signature.save()

    return signature


@transaction.atomic
def reactivate_signature(
    signature_id: UUID | str,
) -> PaymentProviderWebhookSignature:
    """Reactivate an inactive signature record."""
    signature = _get_signature_for_update(
        signature_id,
        include_inactive=True,
    )
    signature.reactivate(save=False)
    signature.full_clean()
    signature.save()

    return signature


@transaction.atomic
def delete_signature(
    signature_id: UUID | str,
) -> None:
    """
    Delete a signature record.

    Deletion is explicit because signature records may be useful for audit
    and verification-history purposes.
    """
    signature = _get_signature_for_update(
        signature_id,
        include_inactive=True,
    )
    signature.delete()