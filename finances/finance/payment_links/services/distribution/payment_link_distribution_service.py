from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_distribution import (
    PaymentLinkDistribution,
)
from core.finance.payment_links.selectors.distribution.payment_link_distribution_selector import (
    get_latest_payment_link_distribution_attempt,
    get_payment_link_distribution_by_id,
    get_payment_link_distribution_by_idempotency_key,
    get_payment_link_distribution_by_provider_reference,
    get_payment_link_distribution_count,
    get_payment_link_distribution_for_update,
    get_payment_link_distribution_queryset,
    get_payment_link_distributions,
    get_payment_link_distributions_for_share,
    get_payment_link_distributions_for_update,
    get_next_payment_link_distribution_attempt_number,
)


DISTRIBUTION_MUTABLE_FIELDS = {
    "distribution_type",
    "destination",
    "provider",
    "provider_reference",
    "idempotency_key",
    "scheduled_at",
    "response_data",
    "metadata",
}

DISTRIBUTION_TERMINAL_STATUSES = {
    PaymentLinkDistribution.Status.DELIVERED,
    PaymentLinkDistribution.Status.FAILED,
    PaymentLinkDistribution.Status.CANCELLED,
}


def _validate_dictionary(value: Any, field: str) -> dict:
    if not isinstance(value, dict):
        raise ValidationError({field: "This field must be a dictionary."})
    return value


def _validate_distribution_type(distribution_type: str) -> None:
    valid_types = PaymentLinkDistribution.DistributionType.values

    if distribution_type not in valid_types:
        raise ValidationError(
            {
                "distribution_type": (
                    f"Invalid distribution type. Expected one of: "
                    f"{', '.join(valid_types)}."
                )
            }
        )


def _validate_status_transition(
    distribution: PaymentLinkDistribution,
    allowed_statuses: set[str],
) -> None:
    if distribution.status not in allowed_statuses:
        raise ValidationError(
            {
                "status": (
                    f"This operation is not allowed for a distribution "
                    f"with status '{distribution.status}'."
                )
            }
        )


def _save_distribution(
    distribution: PaymentLinkDistribution,
    *,
    update_fields: set[str] | list[str] | tuple[str, ...] | None = None,
) -> PaymentLinkDistribution:
    distribution.full_clean()

    try:
        if update_fields is None:
            distribution.save()
        else:
            fields = set(update_fields)
            fields.add("updated_at")
            distribution.save(update_fields=sorted(fields))
    except IntegrityError as exc:
        raise ValidationError(
            {
                "distribution": (
                    "The distribution could not be saved because it "
                    "conflicts with an existing record."
                )
            }
        ) from exc

    return distribution


def _get_distribution_or_raise(
    distribution_id: UUID | str,
    *,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    for_update: bool = False,
) -> PaymentLinkDistribution:
    if for_update:
        distribution = get_payment_link_distribution_for_update(
            distribution_id,
            share_id=share_id,
            organization_id=organization_id,
        )
    else:
        distribution = get_payment_link_distribution_by_id(
            distribution_id,
            share_id=share_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    if distribution is None:
        raise ValidationError(
            {"distribution": "The requested payment link distribution was not found."}
        )

    if context_id is not None and distribution.share.payment_link.context_id != context_id:
        raise ValidationError(
            {"distribution": "The requested payment link distribution was not found."}
        )

    return distribution


def _validate_timestamp_not_before(
    *,
    value,
    reference,
    field: str,
    message: str,
) -> None:
    if value is not None and reference is not None and value < reference:
        raise ValidationError({field: message})


def get_distribution(
    distribution_id: UUID | str,
    *,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = get_payment_link_distribution_by_id(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        context_id=context_id,
    )

    if distribution is None:
        raise ValidationError(
            {"distribution": "The requested payment link distribution was not found."}
        )

    return distribution


def get_distribution_by_idempotency_key(
    idempotency_key: str,
) -> PaymentLinkDistribution | None:
    if not idempotency_key:
        raise ValidationError(
            {"idempotency_key": "An idempotency key is required."}
        )

    return get_payment_link_distribution_by_idempotency_key(idempotency_key)


def get_distribution_by_provider_reference(
    provider_reference: str,
    *,
    provider: str | None = None,
) -> PaymentLinkDistribution | None:
    if not provider_reference:
        raise ValidationError(
            {"provider_reference": "A provider reference is required."}
        )

    return get_payment_link_distribution_by_provider_reference(
        provider_reference,
        provider=provider,
    )


def list_distributions(
    **filters: Any,
):
    return get_payment_link_distributions(**filters)


def list_distributions_for_share(
    share_id: UUID | str,
    **filters: Any,
):
    return get_payment_link_distributions_for_share(
        share_id,
        **filters,
    )


def count_distributions(
    *,
    share_id: UUID | str | None = None,
    payment_link_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    status: str | None = None,
    distribution_type: str | None = None,
) -> int:
    return get_payment_link_distribution_count(
        share_id=share_id,
        payment_link_id=payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        status=status,
        distribution_type=distribution_type,
    )


def create_distribution(
    *,
    share,
    distribution_type: str = PaymentLinkDistribution.DistributionType.DIRECT,
    destination: str = "",
    provider: str = "",
    provider_reference: str = "",
    idempotency_key: str | None = None,
    scheduled_at=None,
    response_data: dict | None = None,
    metadata: dict | None = None,
    status: str = PaymentLinkDistribution.Status.PENDING,
) -> PaymentLinkDistribution:
    _validate_distribution_type(distribution_type)

    if status not in PaymentLinkDistribution.Status.values:
        raise ValidationError({"status": "Invalid distribution status."})

    if status != PaymentLinkDistribution.Status.PENDING:
        raise ValidationError(
            {
                "status": (
                    "New distributions must start in pending status. "
                    "Use the appropriate service operation to change status."
                )
            }
        )

    if idempotency_key:
        existing = get_payment_link_distribution_by_idempotency_key(
            idempotency_key
        )
        if existing is not None:
            if existing.share_id != share.pk:
                raise ValidationError(
                    {
                        "idempotency_key": (
                            "This idempotency key is already associated "
                            "with another payment link share."
                        )
                    }
                )
            return existing

    distribution = PaymentLinkDistribution(
        share=share,
        distribution_type=distribution_type,
        status=PaymentLinkDistribution.Status.PENDING,
        attempt_number=1,
        destination=destination,
        provider=provider,
        provider_reference=provider_reference,
        idempotency_key=idempotency_key,
        scheduled_at=scheduled_at,
        response_data=response_data if response_data is not None else {},
        metadata=metadata if metadata is not None else {},
    )

    _validate_dictionary(distribution.response_data, "response_data")
    _validate_dictionary(distribution.metadata, "metadata")

    with transaction.atomic():
        # Lock the share row to serialize creation of attempts for this share.
        share_model = share.__class__
        locked_share = (
            share_model.objects.select_for_update()
            .get(pk=share.pk)
        )

        if idempotency_key:
            existing = get_payment_link_distribution_by_idempotency_key(
                idempotency_key
            )
            if existing is not None:
                if existing.share_id != locked_share.pk:
                    raise ValidationError(
                        {
                            "idempotency_key": (
                                "This idempotency key is already associated "
                                "with another payment link share."
                            )
                        }
                    )
                return existing

        distribution.share = locked_share
        distribution.attempt_number = (
            get_next_payment_link_distribution_attempt_number(locked_share.pk)
        )

        return _save_distribution(distribution)


@transaction.atomic
def update_distribution(
    distribution_id: UUID | str,
    *,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
    context_id: UUID | str | None = None,
    **changes: Any,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        context_id=context_id,
        for_update=True,
    )

    if distribution.status in DISTRIBUTION_TERMINAL_STATUSES:
        raise ValidationError(
            {"status": "A terminal distribution cannot be modified."}
        )

    unknown_fields = set(changes) - DISTRIBUTION_MUTABLE_FIELDS
    if unknown_fields:
        raise ValidationError(
            {
                "fields": (
                    "Unsupported distribution fields: "
                    f"{', '.join(sorted(unknown_fields))}."
                )
            }
        )

    if "distribution_type" in changes:
        _validate_distribution_type(changes["distribution_type"])

    for field in ("response_data", "metadata"):
        if field in changes:
            _validate_dictionary(changes[field], field)

    for field, value in changes.items():
        setattr(distribution, field, value)

    if not changes:
        return distribution

    return _save_distribution(
        distribution,
        update_fields=set(changes),
    )


@transaction.atomic
def queue_distribution(
    distribution_id: UUID | str,
    *,
    scheduled_at=None,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    _validate_status_transition(
        distribution,
        {PaymentLinkDistribution.Status.PENDING},
    )

    distribution.mark_as_queued(
        scheduled_at=scheduled_at,
        save=False,
    )

    return _save_distribution(
        distribution,
        update_fields={"status", "scheduled_at"},
    )


@transaction.atomic
def start_distribution(
    distribution_id: UUID | str,
    *,
    started_at=None,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    _validate_status_transition(
        distribution,
        {
            PaymentLinkDistribution.Status.PENDING,
            PaymentLinkDistribution.Status.QUEUED,
        },
    )

    effective_started_at = started_at or timezone.now()

    if (
        distribution.scheduled_at is not None
        and distribution.scheduled_at > effective_started_at
    ):
        raise ValidationError(
            {
                "scheduled_at": (
                    "A scheduled distribution cannot start before its "
                    "scheduled time."
                )
            }
        )

    distribution.mark_as_processing(
        started_at=effective_started_at,
        save=False,
    )

    return _save_distribution(
        distribution,
        update_fields={"status", "started_at"},
    )


@transaction.atomic
def mark_distribution_as_sent(
    distribution_id: UUID | str,
    *,
    sent_at=None,
    provider_reference: str | None = None,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    _validate_status_transition(
        distribution,
        {PaymentLinkDistribution.Status.PROCESSING},
    )

    effective_sent_at = sent_at or timezone.now()
    _validate_timestamp_not_before(
        value=effective_sent_at,
        reference=distribution.started_at,
        field="sent_at",
        message="A distribution cannot be sent before processing starts.",
    )

    distribution.mark_as_sent(
        sent_at=effective_sent_at,
        provider_reference=provider_reference,
        save=False,
    )

    return _save_distribution(
        distribution,
        update_fields={
            "status",
            "sent_at",
            "failed_at",
            "error_code",
            "error_message",
            "provider_reference",
        },
    )


@transaction.atomic
def mark_distribution_as_delivered(
    distribution_id: UUID | str,
    *,
    delivered_at=None,
    response_data: dict | None = None,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    if distribution.status == PaymentLinkDistribution.Status.DELIVERED:
        return distribution

    _validate_status_transition(
        distribution,
        {PaymentLinkDistribution.Status.SENT},
    )

    effective_delivered_at = delivered_at or timezone.now()
    _validate_timestamp_not_before(
        value=effective_delivered_at,
        reference=distribution.sent_at,
        field="delivered_at",
        message="A distribution cannot be delivered before it is sent.",
    )

    if response_data is not None:
        distribution.response_data = _validate_dictionary(
            response_data,
            "response_data",
        )

    distribution.mark_as_delivered(
        delivered_at=effective_delivered_at,
        save=False,
    )

    fields = {"status", "delivered_at"}
    if response_data is not None:
        fields.add("response_data")

    return _save_distribution(
        distribution,
        update_fields=fields,
    )


@transaction.atomic
def mark_distribution_as_failed(
    distribution_id: UUID | str,
    *,
    error_code: str = "",
    error_message: str = "",
    failed_at=None,
    response_data: dict | None = None,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    _validate_status_transition(
        distribution,
        {
            PaymentLinkDistribution.Status.PENDING,
            PaymentLinkDistribution.Status.QUEUED,
            PaymentLinkDistribution.Status.PROCESSING,
            PaymentLinkDistribution.Status.SENT,
        },
    )

    effective_failed_at = failed_at or timezone.now()
    _validate_timestamp_not_before(
        value=effective_failed_at,
        reference=distribution.started_at,
        field="failed_at",
        message="A distribution cannot fail before processing starts.",
    )

    if response_data is not None:
        distribution.response_data = _validate_dictionary(
            response_data,
            "response_data",
        )

    distribution.mark_as_failed(
        error_code=error_code,
        error_message=error_message,
        failed_at=effective_failed_at,
        save=False,
    )

    fields = {
        "status",
        "failed_at",
        "error_code",
        "error_message",
    }
    if response_data is not None:
        fields.add("response_data")

    return _save_distribution(
        distribution,
        update_fields=fields,
    )


@transaction.atomic
def cancel_distribution(
    distribution_id: UUID | str,
    *,
    cancelled_at=None,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    if distribution.status == PaymentLinkDistribution.Status.CANCELLED:
        return distribution

    if distribution.status in {
        PaymentLinkDistribution.Status.DELIVERED,
        PaymentLinkDistribution.Status.FAILED,
    }:
        raise ValidationError(
            {"status": "A delivered or failed distribution cannot be cancelled."}
        )

    distribution.cancel(
        cancelled_at=cancelled_at,
        save=False,
    )

    return _save_distribution(
        distribution,
        update_fields={"status", "cancelled_at"},
    )


@transaction.atomic
def retry_distribution(
    distribution_id: UUID | str,
    *,
    distribution_type: str | None = None,
    destination: str | None = None,
    provider: str | None = None,
    idempotency_key: str | None = None,
    scheduled_at=None,
    metadata: dict | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    original = _get_distribution_or_raise(
        distribution_id,
        organization_id=organization_id,
        for_update=True,
    )

    if not original.can_be_retried:
        raise ValidationError(
            {"status": "Only failed distributions can be retried."}
        )

    if idempotency_key:
        existing = get_payment_link_distribution_by_idempotency_key(
            idempotency_key
        )
        if existing is not None:
            if existing.share_id != original.share_id:
                raise ValidationError(
                    {
                        "idempotency_key": (
                            "This idempotency key is already associated "
                            "with another payment link share."
                        )
                    }
                )
            return existing

    retry_type = (
        distribution_type
        or PaymentLinkDistribution.DistributionType.RETRY
    )
    _validate_distribution_type(retry_type)

    retry_metadata = (
        dict(original.metadata)
        if metadata is None
        else _validate_dictionary(metadata, "metadata")
    )

    # Lock the share so concurrent retries cannot allocate the same attempt.
    share_model = original.share.__class__
    locked_share = (
        share_model.objects.select_for_update()
        .get(pk=original.share_id)
    )

    next_attempt_number = (
        get_next_payment_link_distribution_attempt_number(locked_share.pk)
    )

    retry = PaymentLinkDistribution(
        share=locked_share,
        distribution_type=retry_type,
        status=PaymentLinkDistribution.Status.PENDING,
        attempt_number=next_attempt_number,
        destination=(
            original.destination if destination is None else destination
        ),
        provider=original.provider if provider is None else provider,
        idempotency_key=idempotency_key,
        scheduled_at=scheduled_at,
        response_data={},
        metadata=retry_metadata,
    )

    try:
        return _save_distribution(retry)
    except ValidationError:
        raise
    except IntegrityError as exc:
        raise ValidationError(
            {
                "attempt_number": (
                    "A distribution attempt with this number already exists. "
                    "Retry the operation."
                )
            }
        ) from exc


@transaction.atomic
def update_distribution_metadata(
    distribution_id: UUID | str,
    metadata: dict,
    *,
    merge: bool = True,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    incoming_metadata = _validate_dictionary(metadata, "metadata")

    if merge:
        updated_metadata = dict(distribution.metadata)
        updated_metadata.update(incoming_metadata)
    else:
        updated_metadata = dict(incoming_metadata)

    distribution.metadata = updated_metadata

    return _save_distribution(
        distribution,
        update_fields={"metadata"},
    )


@transaction.atomic
def update_distribution_response(
    distribution_id: UUID | str,
    response_data: dict,
    *,
    merge: bool = True,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    incoming_response = _validate_dictionary(
        response_data,
        "response_data",
    )

    if merge:
        updated_response = dict(distribution.response_data)
        updated_response.update(incoming_response)
    else:
        updated_response = dict(incoming_response)

    distribution.response_data = updated_response

    return _save_distribution(
        distribution,
        update_fields={"response_data"},
    )


@transaction.atomic
def update_distribution_provider_reference(
    distribution_id: UUID | str,
    provider_reference: str,
    *,
    provider: str | None = None,
    share_id: UUID | str | None = None,
    organization_id: UUID | str | None = None,
) -> PaymentLinkDistribution:
    if not provider_reference:
        raise ValidationError(
            {"provider_reference": "A provider reference is required."}
        )

    distribution = _get_distribution_or_raise(
        distribution_id,
        share_id=share_id,
        organization_id=organization_id,
        for_update=True,
    )

    distribution.provider_reference = provider_reference
    fields = {"provider_reference"}

    if provider is not None:
        distribution.provider = provider
        fields.add("provider")

    return _save_distribution(
        distribution,
        update_fields=fields,
    )


@transaction.atomic
def bulk_cancel_distributions(
    distribution_ids: list[UUID | str],
    *,
    organization_id: UUID | str | None = None,
    cancelled_at=None,
) -> int:
    if not distribution_ids:
        return 0

    distributions = get_payment_link_distributions_for_update(
        distribution_ids=distribution_ids,
        organization_id=organization_id,
    )

    effective_cancelled_at = cancelled_at or timezone.now()
    cancelled_count = 0

    for distribution in distributions:
        if distribution.status in DISTRIBUTION_TERMINAL_STATUSES:
            continue

        distribution.cancel(
            cancelled_at=effective_cancelled_at,
            save=False,
        )
        _save_distribution(
            distribution,
            update_fields={"status", "cancelled_at"},
        )
        cancelled_count += 1

    return cancelled_count


def distribution_exists(
    *,
    distribution_id: UUID | str | None = None,
    share_id: UUID | str | None = None,
    idempotency_key: str | None = None,
    provider_reference: str | None = None,
) -> bool:
    from core.finance.payment_links.selectors.distribution.payment_link_distribution_selector import (
        payment_link_distribution_exists,
    )

    return payment_link_distribution_exists(
        distribution_id=distribution_id,
        share_id=share_id,
        idempotency_key=idempotency_key,
        provider_reference=provider_reference,
    )


def get_latest_distribution_attempt(
    share_id: UUID | str,
) -> PaymentLinkDistribution | None:
    return get_latest_payment_link_distribution_attempt(share_id)


def get_distribution_queryset():
    return get_payment_link_distribution_queryset()