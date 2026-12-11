from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_request import (
    PaymentProviderAPIRequest,
)
from core.finance.payment_providers.selectors.provider_api.payment_provider_api_request_selector import (
    get_payment_provider_api_request_by_id,
    get_payment_provider_api_request_by_idempotency_key,
    get_payment_provider_api_request_by_reference,
    get_payment_provider_api_request_queryset,
)


REQUEST_UPDATE_FIELDS = {
    "api_endpoint",
    "reference",
    "external_reference",
    "idempotency_key",
    "environment",
    "http_method",
    "request_url",
    "request_headers",
    "request_query_params",
    "request_payload",
    "timeout_seconds",
    "retryable",
    "correlation_id",
    "metadata",
}

EXECUTION_UPDATE_FIELDS = {
    "external_reference",
    "timeout_seconds",
    "retryable",
    "correlation_id",
    "metadata",
}

TERMINAL_STATUSES = {
    PaymentProviderAPIRequest.Status.SUCCEEDED,
    PaymentProviderAPIRequest.Status.FAILED,
    PaymentProviderAPIRequest.Status.TIMEOUT,
    PaymentProviderAPIRequest.Status.CANCELLED,
}

RETRYABLE_STATUSES = {
    PaymentProviderAPIRequest.Status.FAILED,
    PaymentProviderAPIRequest.Status.TIMEOUT,
}


def _validate_fields(data, allowed_fields):
    """Reject fields that are not explicitly editable through a service."""
    invalid_fields = set(data) - allowed_fields

    if invalid_fields:
        raise ValidationError(
            {
                "fields": (
                    "Unsupported fields: "
                    + ", ".join(sorted(invalid_fields))
                )
            }
        )


def _get_request_for_update(request_id):
    """Retrieve and lock a request before changing its state."""
    if not request_id:
        raise ValidationError({"request_id": "A request ID is required."})

    request = (
        get_payment_provider_api_request_queryset()
        .select_for_update(of=("self",))
        .filter(pk=request_id)
        .first()
    )

    if request is None:
        raise ValidationError(
            {"request": "Payment provider API request was not found."}
        )

    return request


def _validate_request(request):
    """Run complete model validation before persisting a request."""
    request.full_clean()
    return request


def _validate_metadata(metadata):
    """Ensure supplied metadata is a JSON object."""
    if metadata is not None and not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Request metadata must be a JSON object."}
        )


def _calculate_duration(started_at, completed_at):
    """Calculate elapsed request time in milliseconds."""
    if not started_at or not completed_at:
        return None

    duration = (completed_at - started_at).total_seconds()
    return max(0, round(duration * 1000))


def _save_request(request, fields):
    """Persist selected fields while updating the modification timestamp."""
    update_fields = list(dict.fromkeys([*fields, "updated_at"]))
    request.save(update_fields=update_fields)
    return request


@transaction.atomic
def create_payment_provider_api_request(
    *,
    payment_provider,
    reference,
    environment,
    request_url,
    api_endpoint=None,
    external_reference="",
    idempotency_key="",
    http_method=PaymentProviderAPIRequest.HTTPMethod.POST,
    request_headers=None,
    request_query_params=None,
    request_payload=None,
    timeout_seconds=30,
    retryable=False,
    correlation_id="",
    metadata=None,
):
    """
    Create a pending outbound API request.

    An existing request with the same non-empty provider-scoped idempotency
    key and environment is returned instead of creating another request.
    Callers remain responsible for ensuring that logged request data does
    not contain credentials, tokens, or sensitive payment information.
    """
    if payment_provider is None:
        raise ValidationError(
            {"payment_provider": "A payment provider is required."}
        )

    if idempotency_key:
        existing_request = get_payment_provider_api_request_by_idempotency_key(
            payment_provider_id=getattr(
                payment_provider,
                "pk",
                payment_provider,
            ),
            idempotency_key=idempotency_key,
            environment=environment,
        )

        if existing_request is not None:
            return existing_request

    _validate_metadata(metadata)

    request = PaymentProviderAPIRequest(
        payment_provider=payment_provider,
        api_endpoint=api_endpoint,
        reference=reference,
        external_reference=external_reference,
        idempotency_key=idempotency_key,
        environment=environment,
        http_method=http_method,
        request_url=request_url,
        request_headers=(
            request_headers if request_headers is not None else {}
        ),
        request_query_params=(
            request_query_params
            if request_query_params is not None
            else {}
        ),
        request_payload=request_payload,
        status=PaymentProviderAPIRequest.Status.PENDING,
        timeout_seconds=timeout_seconds,
        retryable=retryable,
        correlation_id=correlation_id,
        metadata=metadata if metadata is not None else {},
    )

    _validate_request(request)
    request.save()

    return request


@transaction.atomic
def update_payment_provider_api_request(request_id, **updates):
    """
    Update editable configuration fields on a pending API request.

    Execution status and timing fields are managed through dedicated
    lifecycle operations.
    """
    _validate_fields(updates, REQUEST_UPDATE_FIELDS)
    _validate_metadata(updates.get("metadata"))

    request = _get_request_for_update(request_id)

    if request.status != PaymentProviderAPIRequest.Status.PENDING:
        raise ValidationError(
            {
                "status": (
                    "Only pending API requests can have their configuration "
                    "updated."
                )
            }
        )

    if request.started_at is not None:
        raise ValidationError(
            {
                "started_at": (
                    "A request that has started execution cannot be "
                    "reconfigured."
                )
            }
        )

    for field, value in updates.items():
        setattr(request, field, value)

    _validate_request(request)

    if updates:
        _save_request(request, updates)

    return request


@transaction.atomic
def delete_payment_provider_api_request(request_id):
    """Delete a pending API request that has not started execution."""
    request = _get_request_for_update(request_id)

    if request.status != PaymentProviderAPIRequest.Status.PENDING:
        raise ValidationError(
            {"status": "Only pending API requests can be deleted."}
        )

    if request.started_at is not None:
        raise ValidationError(
            {
                "started_at": (
                    "An API request that has started execution cannot be "
                    "deleted."
                )
            }
        )

    request.delete()
    return True


def get_payment_provider_api_request_or_raise(request_id):
    """Return an API request by ID or raise a validation error."""
    request = get_payment_provider_api_request_by_id(request_id)

    if request is None:
        raise ValidationError(
            {"request": "Payment provider API request was not found."}
        )

    return request


def get_payment_provider_api_request_by_reference_or_raise(reference):
    """Return an API request by its unique reference or raise an error."""
    request = get_payment_provider_api_request_by_reference(reference)

    if request is None:
        raise ValidationError(
            {"reference": "Payment provider API request was not found."}
        )

    return request


def get_payment_provider_api_request_for_idempotency_key(
    *,
    payment_provider_id,
    idempotency_key,
    environment=None,
):
    """Retrieve the latest request matching a provider-scoped idempotency key."""
    if not payment_provider_id or not idempotency_key:
        return None

    return get_payment_provider_api_request_by_idempotency_key(
        payment_provider_id=payment_provider_id,
        idempotency_key=idempotency_key,
        environment=environment,
    )


@transaction.atomic
def start_payment_provider_api_request(request_id, *, started_at=None):
    """
    Move a pending request into processing.

    A request can only be started once per attempt. A retry must first be
    prepared through prepare_payment_provider_api_request_retry().
    """
    request = _get_request_for_update(request_id)

    if request.status != PaymentProviderAPIRequest.Status.PENDING:
        raise ValidationError(
            {"status": "Only pending API requests can be started."}
        )

    if request.started_at is not None:
        raise ValidationError(
            {"started_at": "This request attempt has already been started."}
        )

    request.started_at = started_at or timezone.now()
    request.completed_at = None
    request.duration_ms = None
    request.status = PaymentProviderAPIRequest.Status.PROCESSING

    _validate_request(request)

    return _save_request(
        request,
        [
            "started_at",
            "completed_at",
            "duration_ms",
            "status",
        ],
    )


@transaction.atomic
def complete_payment_provider_api_request(
    request_id,
    *,
    status,
    completed_at=None,
    duration_ms=None,
    retryable=None,
    external_reference=None,
    metadata=None,
):
    """
    Finalize a processing request with a terminal execution status.

    Completion timestamps and duration are calculated when they are not
    explicitly supplied. Only failed and timed-out requests may remain
    eligible for retry.
    """
    if status not in TERMINAL_STATUSES:
        raise ValidationError(
            {"status": "A valid terminal request status is required."}
        )

    _validate_metadata(metadata)

    request = _get_request_for_update(request_id)

    if request.status != PaymentProviderAPIRequest.Status.PROCESSING:
        raise ValidationError(
            {
                "status": (
                    "Only processing API requests can be completed."
                )
            }
        )

    completion_time = completed_at or timezone.now()

    request.status = status
    request.completed_at = completion_time

    if duration_ms is not None:
        request.duration_ms = duration_ms
    else:
        request.duration_ms = _calculate_duration(
            request.started_at,
            completion_time,
        )

    if retryable is not None:
        request.retryable = retryable
    else:
        request.retryable = status in RETRYABLE_STATUSES

    if external_reference is not None:
        request.external_reference = external_reference

    if metadata is not None:
        request.metadata = metadata

    _validate_request(request)

    return _save_request(
        request,
        [
            "status",
            "completed_at",
            "duration_ms",
            "retryable",
            "external_reference",
            "metadata",
        ],
    )


@transaction.atomic
def succeed_payment_provider_api_request(
    request_id,
    *,
    external_reference=None,
    completed_at=None,
    duration_ms=None,
    metadata=None,
):
    """Mark a processing API request as successfully completed."""
    return complete_payment_provider_api_request(
        request_id,
        status=PaymentProviderAPIRequest.Status.SUCCEEDED,
        completed_at=completed_at,
        duration_ms=duration_ms,
        retryable=False,
        external_reference=external_reference,
        metadata=metadata,
    )


@transaction.atomic
def fail_payment_provider_api_request(
    request_id,
    *,
    retryable=False,
    completed_at=None,
    duration_ms=None,
    external_reference=None,
    metadata=None,
):
    """Mark a processing API request as failed."""
    return complete_payment_provider_api_request(
        request_id,
        status=PaymentProviderAPIRequest.Status.FAILED,
        completed_at=completed_at,
        duration_ms=duration_ms,
        retryable=retryable,
        external_reference=external_reference,
        metadata=metadata,
    )


@transaction.atomic
def timeout_payment_provider_api_request(
    request_id,
    *,
    retryable=True,
    completed_at=None,
    metadata=None,
):
    """Mark a processing API request as timed out."""
    return complete_payment_provider_api_request(
        request_id,
        status=PaymentProviderAPIRequest.Status.TIMEOUT,
        completed_at=completed_at,
        retryable=retryable,
        metadata=metadata,
    )


@transaction.atomic
def cancel_payment_provider_api_request(
    request_id,
    *,
    completed_at=None,
    metadata=None,
):
    """
    Cancel a pending or processing request.

    Cancellation is terminal and records a completion timestamp. A pending
    request that has never started has no execution duration.
    """
    _validate_metadata(metadata)

    request = _get_request_for_update(request_id)

    allowed_statuses = {
        PaymentProviderAPIRequest.Status.PENDING,
        PaymentProviderAPIRequest.Status.PROCESSING,
    }

    if request.status not in allowed_statuses:
        raise ValidationError(
            {
                "status": (
                    "Only pending or processing API requests can be "
                    "cancelled."
                )
            }
        )

    completion_time = completed_at or timezone.now()

    request.status = PaymentProviderAPIRequest.Status.CANCELLED
    request.completed_at = completion_time
    request.retryable = False

    if request.started_at:
        request.duration_ms = _calculate_duration(
            request.started_at,
            completion_time,
        )
    else:
        request.duration_ms = None

    if metadata is not None:
        request.metadata = metadata

    _validate_request(request)

    return _save_request(
        request,
        [
            "status",
            "completed_at",
            "duration_ms",
            "retryable",
            "metadata",
        ],
    )


@transaction.atomic
def mark_payment_provider_api_request_retryable(
    request_id,
    *,
    retryable=True,
):
    """Change retry eligibility on a failed or timed-out request."""
    request = _get_request_for_update(request_id)

    if request.status not in RETRYABLE_STATUSES:
        raise ValidationError(
            {
                "status": (
                    "Only failed or timed-out requests can have their "
                    "retry eligibility changed."
                )
            }
        )

    request.retryable = bool(retryable)
    _validate_request(request)

    return _save_request(request, ["retryable"])


@transaction.atomic
def prepare_payment_provider_api_request_retry(
    request_id,
    *,
    timeout_seconds=None,
    metadata=None,
):
    """
    Reset a retryable failed or timed-out request for another execution.

    The existing request record is retained. Attempt and retry counters are
    incremented, and execution timestamps and duration are reset.
    """
    _validate_metadata(metadata)

    request = _get_request_for_update(request_id)

    if request.status not in RETRYABLE_STATUSES:
        raise ValidationError(
            {
                "status": (
                    "Only failed or timed-out requests can be retried."
                )
            }
        )

    if not request.retryable:
        raise ValidationError(
            {"retryable": "This API request is not eligible for retry."}
        )

    if request.attempt_number >= 100:
        raise ValidationError(
            {
                "attempt_number": (
                    "The maximum number of request attempts has been reached."
                )
            }
        )

    if request.retry_count >= 100:
        raise ValidationError(
            {
                "retry_count": (
                    "The maximum number of retries has been reached."
                )
            }
        )

    request.attempt_number += 1
    request.retry_count += 1
    request.status = PaymentProviderAPIRequest.Status.PENDING
    request.started_at = None
    request.completed_at = None
    request.duration_ms = None

    if timeout_seconds is not None:
        request.timeout_seconds = timeout_seconds

    if metadata is not None:
        request.metadata = metadata

    _validate_request(request)

    return _save_request(
        request,
        [
            "attempt_number",
            "retry_count",
            "status",
            "started_at",
            "completed_at",
            "duration_ms",
            "timeout_seconds",
            "metadata",
        ],
    )


@transaction.atomic
def update_payment_provider_api_request_execution(
    request_id,
    **updates,
):
    """
    Update permitted execution metadata without changing lifecycle state.

    Status transitions and execution timestamps must be handled by their
    dedicated lifecycle operations.
    """
    _validate_fields(updates, EXECUTION_UPDATE_FIELDS)
    _validate_metadata(updates.get("metadata"))

    request = _get_request_for_update(request_id)

    if request.status in TERMINAL_STATUSES:
        raise ValidationError(
            {
                "status": (
                    "Execution details cannot be changed after a request "
                    "has reached a terminal status."
                )
            }
        )

    for field, value in updates.items():
        setattr(request, field, value)

    _validate_request(request)

    if updates:
        _save_request(request, updates)

    return request


@transaction.atomic
def increment_payment_provider_api_request_retry_count(request_id):
    """
    Increment the retry counter without exceeding the model's maximum.

    This operation does not make a request retryable or change its status.
    Use prepare_payment_provider_api_request_retry() to initiate a retry.
    """
    request = _get_request_for_update(request_id)

    if request.retry_count >= 100:
        raise ValidationError(
            {
                "retry_count": (
                    "The maximum number of retries has been reached."
                )
            }
        )

    request.retry_count += 1
    _validate_request(request)

    return _save_request(request, ["retry_count"])