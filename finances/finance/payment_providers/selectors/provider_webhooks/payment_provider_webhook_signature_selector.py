from uuid import UUID

from django.db.models import QuerySet

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_signature import (
    PaymentProviderWebhookSignature,
)


def get_signature_queryset(
    *,
    include_inactive: bool = False,
    select_related: bool = True,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """
    Return the base queryset for webhook signature records.

    Related endpoint, provider, provider account, and event objects are
    selected by default to avoid unnecessary database queries.
    """
    queryset = PaymentProviderWebhookSignature.objects.all()

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    if select_related:
        queryset = queryset.select_related(
            "endpoint",
            "endpoint__provider",
            "endpoint__provider_account",
            "event",
            "event__provider",
            "event__provider_account",
        )

    return queryset


def get_signature_by_id(
    signature_id: UUID | str,
    *,
    include_inactive: bool = False,
) -> PaymentProviderWebhookSignature | None:
    """Retrieve a webhook signature by its primary key."""
    return get_signature_queryset(
        include_inactive=include_inactive,
    ).filter(pk=signature_id).first()


def get_signature_by_id_or_raise(
    signature_id: UUID | str,
    *,
    include_inactive: bool = False,
) -> PaymentProviderWebhookSignature:
    """Retrieve a webhook signature by primary key or raise DoesNotExist."""
    return get_signature_queryset(
        include_inactive=include_inactive,
    ).get(pk=signature_id)


def get_signatures(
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
) -> QuerySet[PaymentProviderWebhookSignature]:
    """
    Retrieve webhook signatures using optional filters.

    Results are ordered according to the model's default ordering and include
    commonly accessed related objects.
    """
    queryset = get_signature_queryset(
        include_inactive=include_inactive,
    )

    if endpoint_id is not None:
        queryset = queryset.filter(endpoint_id=endpoint_id)

    if event_id is not None:
        queryset = queryset.filter(event_id=event_id)

    if provider_id is not None:
        queryset = queryset.filter(endpoint__provider_id=provider_id)

    if provider_account_id is not None:
        queryset = queryset.filter(
            endpoint__provider_account_id=provider_account_id,
        )

    if algorithm is not None:
        queryset = queryset.filter(algorithm=algorithm)

    if verification_status is not None:
        queryset = queryset.filter(
            verification_status=verification_status,
        )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if key_identifier is not None:
        queryset = queryset.filter(key_identifier=key_identifier)

    if payload_hash is not None:
        queryset = queryset.filter(payload_hash=payload_hash)

    if signature_value_hash is not None:
        queryset = queryset.filter(
            signature_value_hash=signature_value_hash,
        )

    if signed_after is not None:
        queryset = queryset.filter(signed_at__gte=signed_after)

    if signed_before is not None:
        queryset = queryset.filter(signed_at__lte=signed_before)

    if verified_after is not None:
        queryset = queryset.filter(verified_at__gte=verified_after)

    if verified_before is not None:
        queryset = queryset.filter(verified_at__lte=verified_before)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    return queryset


def get_signatures_for_endpoint(
    endpoint_id: UUID | str,
    *,
    verification_status: str | None = None,
    algorithm: str | None = None,
    include_inactive: bool = False,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve signatures belonging to a specific webhook endpoint."""
    return get_signatures(
        endpoint_id=endpoint_id,
        verification_status=verification_status,
        algorithm=algorithm,
        include_inactive=include_inactive,
    )


def get_signatures_for_event(
    event_id: UUID | str,
    *,
    verification_status: str | None = None,
    include_inactive: bool = False,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve signatures associated with a specific webhook event."""
    return get_signatures(
        event_id=event_id,
        verification_status=verification_status,
        include_inactive=include_inactive,
    )


def get_signatures_for_provider(
    provider_id: UUID | str,
    *,
    verification_status: str | None = None,
    algorithm: str | None = None,
    include_inactive: bool = False,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve webhook signatures belonging to a payment provider."""
    return get_signatures(
        provider_id=provider_id,
        verification_status=verification_status,
        algorithm=algorithm,
        include_inactive=include_inactive,
    )


def get_signatures_for_provider_account(
    provider_account_id: UUID | str,
    *,
    verification_status: str | None = None,
    include_inactive: bool = False,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve signatures belonging to a provider account."""
    return get_signatures(
        provider_account_id=provider_account_id,
        verification_status=verification_status,
        include_inactive=include_inactive,
    )


def get_pending_signatures(
    *,
    endpoint_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    limit: int | None = None,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve active signatures awaiting verification."""
    queryset = get_signatures(
        endpoint_id=endpoint_id,
        provider_id=provider_id,
        verification_status=(
            PaymentProviderWebhookSignature.VerificationStatus.PENDING
        ),
    )

    if limit is not None:
        queryset = queryset[:limit]

    return queryset


def get_verified_signatures(
    *,
    endpoint_id: UUID | str | None = None,
    event_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    verified_after=None,
    verified_before=None,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve successfully verified signatures."""
    return get_signatures(
        endpoint_id=endpoint_id,
        event_id=event_id,
        provider_id=provider_id,
        verification_status=(
            PaymentProviderWebhookSignature.VerificationStatus.VERIFIED
        ),
        verified_after=verified_after,
        verified_before=verified_before,
    )


def get_failed_signatures(
    *,
    endpoint_id: UUID | str | None = None,
    event_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    created_after=None,
    created_before=None,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve signatures whose verification failed."""
    return get_signatures(
        endpoint_id=endpoint_id,
        event_id=event_id,
        provider_id=provider_id,
        verification_status=(
            PaymentProviderWebhookSignature.VerificationStatus.FAILED
        ),
        created_after=created_after,
        created_before=created_before,
    )


def get_skipped_signatures(
    *,
    endpoint_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve signatures for which verification was skipped."""
    return get_signatures(
        endpoint_id=endpoint_id,
        provider_id=provider_id,
        verification_status=(
            PaymentProviderWebhookSignature.VerificationStatus.SKIPPED
        ),
    )


def get_signatures_by_payload_hash(
    payload_hash: str,
    *,
    endpoint_id: UUID | str | None = None,
    include_inactive: bool = False,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """
    Retrieve signatures matching a payload fingerprint.

    This can help identify repeated webhook payloads without retrieving or
    storing the raw payload.
    """
    return get_signatures(
        payload_hash=payload_hash,
        endpoint_id=endpoint_id,
        include_inactive=include_inactive,
    )


def get_signatures_by_signature_hash(
    signature_value_hash: str,
    *,
    endpoint_id: UUID | str | None = None,
    include_inactive: bool = False,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve records matching a hashed signature value."""
    return get_signatures(
        signature_value_hash=signature_value_hash,
        endpoint_id=endpoint_id,
        include_inactive=include_inactive,
    )


def get_signatures_by_key_identifier(
    key_identifier: str,
    *,
    endpoint_id: UUID | str | None = None,
    include_inactive: bool = False,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve signatures associated with a signing key identifier."""
    return get_signatures(
        key_identifier=key_identifier,
        endpoint_id=endpoint_id,
        include_inactive=include_inactive,
    )


def get_latest_signature_for_endpoint(
    endpoint_id: UUID | str,
    *,
    include_inactive: bool = False,
) -> PaymentProviderWebhookSignature | None:
    """Retrieve the most recently created signature for an endpoint."""
    return (
        get_signatures_for_endpoint(
            endpoint_id,
            include_inactive=include_inactive,
        )
        .order_by("-created_at")
        .first()
    )


def get_latest_verified_signature_for_endpoint(
    endpoint_id: UUID | str,
) -> PaymentProviderWebhookSignature | None:
    """Retrieve the most recently verified signature for an endpoint."""
    return (
        get_verified_signatures(endpoint_id=endpoint_id)
        .order_by("-verified_at", "-created_at")
        .first()
    )


def get_latest_failed_signature_for_endpoint(
    endpoint_id: UUID | str,
) -> PaymentProviderWebhookSignature | None:
    """Retrieve the most recently failed signature for an endpoint."""
    return (
        get_failed_signatures(endpoint_id=endpoint_id)
        .order_by("-created_at")
        .first()
    )


def get_signatures_with_verification_errors(
    *,
    endpoint_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """Retrieve failed signatures containing verification error details."""
    queryset = get_signatures(
        endpoint_id=endpoint_id,
        provider_id=provider_id,
        verification_status=(
            PaymentProviderWebhookSignature.VerificationStatus.FAILED
        ),
    )

    return queryset.exclude(
        verification_error_code="",
        verification_error_message="",
    )


def get_signatures_for_verification_retry(
    *,
    endpoint_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    limit: int | None = None,
) -> QuerySet[PaymentProviderWebhookSignature]:
    """
    Retrieve active failed signatures for inspection or retry workflows.

    This selector does not change verification state or initiate retries.
    """
    queryset = get_signatures(
        endpoint_id=endpoint_id,
        provider_id=provider_id,
        verification_status=(
            PaymentProviderWebhookSignature.VerificationStatus.FAILED
        ),
    ).order_by("created_at")

    if limit is not None:
        queryset = queryset[:limit]

    return queryset


def count_signatures(
    *,
    endpoint_id: UUID | str | None = None,
    event_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    provider_account_id: UUID | str | None = None,
    algorithm: str | None = None,
    verification_status: str | None = None,
    is_active: bool | None = None,
    created_after=None,
    created_before=None,
) -> int:
    """Count webhook signatures matching the supplied filters."""
    return get_signatures(
        endpoint_id=endpoint_id,
        event_id=event_id,
        provider_id=provider_id,
        provider_account_id=provider_account_id,
        algorithm=algorithm,
        verification_status=verification_status,
        is_active=is_active,
        created_after=created_after,
        created_before=created_before,
    ).count()


def signature_exists(
    *,
    endpoint_id: UUID | str,
    payload_hash: str,
    include_inactive: bool = False,
) -> bool:
    """Check whether an endpoint has a signature for a payload fingerprint."""
    return get_signatures(
        endpoint_id=endpoint_id,
        payload_hash=payload_hash,
        include_inactive=include_inactive,
    ).exists()


def has_verified_signature(
    *,
    endpoint_id: UUID | str,
    payload_hash: str | None = None,
) -> bool:
    """Check whether an endpoint has a verified signature."""
    queryset = get_verified_signatures(endpoint_id=endpoint_id)

    if payload_hash is not None:
        queryset = queryset.filter(payload_hash=payload_hash)

    return queryset.exists()


def has_failed_signature(
    *,
    endpoint_id: UUID | str,
    payload_hash: str | None = None,
) -> bool:
    """Check whether an endpoint has a failed signature."""
    queryset = get_failed_signatures(endpoint_id=endpoint_id)

    if payload_hash is not None:
        queryset = queryset.filter(payload_hash=payload_hash)

    return queryset.exists()


def get_signature_status_counts(
    *,
    endpoint_id: UUID | str | None = None,
    provider_id: UUID | str | None = None,
    include_inactive: bool = False,
) -> dict[str, int]:
    """
    Return signature counts grouped by verification status.

    The returned mapping includes every declared verification status,
    including statuses with zero matching records.
    """
    queryset = get_signature_queryset(
        include_inactive=include_inactive,
        select_related=False,
    )

    if endpoint_id is not None:
        queryset = queryset.filter(endpoint_id=endpoint_id)

    if provider_id is not None:
        queryset = queryset.filter(endpoint__provider_id=provider_id)

    counts = {
        row["verification_status"]: row["count"]
        for row in queryset.values("verification_status").annotate(
            count=__import__("django.db.models", fromlist=["Count"]).Count("id")
        )
    }

    return {
        status: counts.get(status, 0)
        for status, _label in PaymentProviderWebhookSignature.VerificationStatus.choices
    }