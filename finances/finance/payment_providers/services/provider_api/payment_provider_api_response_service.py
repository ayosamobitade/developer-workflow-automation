from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_response import (
    PaymentProviderAPIResponse,
)
from core.finance.payment_providers.selectors.provider_api.payment_provider_api_response_selector import (
    get_payment_provider_api_response_by_api_request_id,
    get_payment_provider_api_response_by_id,
    get_payment_provider_api_response_for_request_or_raise,
    get_payment_provider_api_response_or_raise,
)


RESPONSE_STATUS_RECEIVED = PaymentProviderAPIResponse.Status.RECEIVED
RESPONSE_STATUS_EMPTY = PaymentProviderAPIResponse.Status.EMPTY
RESPONSE_STATUS_INVALID = PaymentProviderAPIResponse.Status.INVALID

ALLOWED_RESPONSE_STATUSES = {
    RESPONSE_STATUS_RECEIVED,
    RESPONSE_STATUS_EMPTY,
    RESPONSE_STATUS_INVALID,
}

UPDATABLE_RESPONSE_FIELDS = {
    "status",
    "http_status_code",
    "response_headers",
    "response_body",
    "response_payload",
    "content_type",
    "content_length",
    "received_at",
    "duration_ms",
    "is_successful",
    "metadata",
}


def _validate_response_data(response, *, exclude=None):
    """
    Run complete model validation and expose field-level validation errors.
    """
    try:
        response.full_clean(exclude=exclude)
    except ValidationError:
        raise


def _save_response(response, *, update_fields=None):
    """
    Validate and persist a response.

    The database enforces the one-to-one request relationship. Convert a
    uniqueness race into a field-level validation error for service callers.
    """
    _validate_response_data(response)

    try:
        if update_fields is None:
            response.save()
        else:
            response.save(update_fields=update_fields)
    except IntegrityError as exc:
        raise ValidationError(
            {
                "api_request": (
                    "A response already exists for this API request, "
                    "or the response violates a database constraint."
                )
            }
        ) from exc

    return response


@transaction.atomic
def create_payment_provider_api_response(
    *,
    api_request,
    status=RESPONSE_STATUS_RECEIVED,
    http_status_code=None,
    response_headers=None,
    response_body="",
    response_payload=None,
    content_type="",
    content_length=None,
    received_at=None,
    duration_ms=None,
    is_successful=None,
    metadata=None,
):
    """
    Create the response associated with an outbound provider API request.

    Each request can have only one response. If a response already exists,
    this operation returns that existing response rather than creating a
    duplicate or overwriting previously recorded response data.
    """
    if api_request is None or not getattr(api_request, "pk", None):
        raise ValidationError(
            {"api_request": "A saved API request is required."}
        )

    existing_response = get_payment_provider_api_response_by_api_request_id(
        api_request.pk
    )
    if existing_response is not None:
        return existing_response

    if status is None:
        status = RESPONSE_STATUS_RECEIVED

    response = PaymentProviderAPIResponse(
        api_request=api_request,
        status=status,
        http_status_code=http_status_code,
        response_headers=(
            {} if response_headers is None else response_headers
        ),
        response_body=response_body or "",
        response_payload=response_payload,
        content_type=content_type or "",
        content_length=content_length,
        received_at=received_at or timezone.now(),
        duration_ms=duration_ms,
        is_successful=is_successful,
        metadata={} if metadata is None else metadata,
    )

    return _save_response(response)


@transaction.atomic
def update_payment_provider_api_response(
    response_id,
    *,
    updates,
):
    """
    Update explicitly allowed response fields.

    The response is locked before modification to prevent concurrent updates
    from silently overwriting one another.
    """
    if not response_id:
        raise ValidationError(
            {"response_id": "A response ID is required."}
        )

    if not isinstance(updates, dict):
        raise ValidationError(
            {"updates": "Updates must be supplied as a dictionary."}
        )

    if not updates:
        raise ValidationError(
            {"updates": "At least one response field must be supplied."}
        )

    unknown_fields = set(updates) - UPDATABLE_RESPONSE_FIELDS
    if unknown_fields:
        raise ValidationError(
            {
                "updates": (
                    "Unsupported response fields: "
                    + ", ".join(sorted(unknown_fields))
                )
            }
        )

    response = (
        PaymentProviderAPIResponse.objects.select_for_update()
        .filter(pk=response_id)
        .first()
    )
    if response is None:
        raise ValidationError(
            {"response_id": "The requested API response does not exist."}
        )

    for field_name, value in updates.items():
        setattr(response, field_name, value)

    response.updated_at = timezone.now()

    update_fields = set(updates)
    update_fields.add("updated_at")

    return _save_response(
        response,
        update_fields=sorted(update_fields),
    )


@transaction.atomic
def update_payment_provider_api_response_status(
    response_id,
    *,
    status,
):
    """
    Change the response classification after validating the resulting model.
    """
    if status not in ALLOWED_RESPONSE_STATUSES:
        raise ValidationError(
            {"status": "Select a valid API response status."}
        )

    return update_payment_provider_api_response(
        response_id,
        updates={"status": status},
    )


@transaction.atomic
def record_payment_provider_api_response(
    *,
    api_request,
    http_status_code=None,
    response_headers=None,
    response_body="",
    response_payload=None,
    content_type="",
    content_length=None,
    received_at=None,
    duration_ms=None,
    is_successful=None,
    metadata=None,
    status=RESPONSE_STATUS_RECEIVED,
):
    """
    Record a provider response, classifying empty or invalid responses.

    An empty response cannot contain a body or parsed payload. An invalid
    response may retain its sanitized raw body but cannot contain a parsed
    JSON payload. These rules are enforced by model validation.
    """
    if status is None:
        status = RESPONSE_STATUS_RECEIVED

    if status == RESPONSE_STATUS_RECEIVED:
        if not response_body and response_payload is None:
            status = RESPONSE_STATUS_EMPTY
    elif status == RESPONSE_STATUS_EMPTY:
        response_body = ""
        response_payload = None
    elif status == RESPONSE_STATUS_INVALID:
        response_payload = None

    return create_payment_provider_api_response(
        api_request=api_request,
        status=status,
        http_status_code=http_status_code,
        response_headers=response_headers,
        response_body=response_body,
        response_payload=response_payload,
        content_type=content_type,
        content_length=content_length,
        received_at=received_at,
        duration_ms=duration_ms,
        is_successful=is_successful,
        metadata=metadata,
    )


@transaction.atomic
def mark_payment_provider_api_response_empty(
    response_id,
    *,
    received_at=None,
    http_status_code=None,
    response_headers=None,
    content_type="",
    content_length=None,
    duration_ms=None,
    is_successful=None,
    metadata=None,
):
    """
    Mark a response as empty and clear any previously stored body or payload.
    """
    response = get_payment_provider_api_response_or_raise(response_id)

    return update_payment_provider_api_response(
        response.pk,
        updates={
            "status": RESPONSE_STATUS_EMPTY,
            "http_status_code": http_status_code,
            "response_headers": (
                {} if response_headers is None else response_headers
            ),
            "response_body": "",
            "response_payload": None,
            "content_type": content_type or "",
            "content_length": content_length,
            "received_at": received_at or response.received_at,
            "duration_ms": duration_ms,
            "is_successful": is_successful,
            "metadata": (
                response.metadata if metadata is None else metadata
            ),
        },
    )


@transaction.atomic
def mark_payment_provider_api_response_invalid(
    response_id,
    *,
    response_body=None,
    received_at=None,
    http_status_code=None,
    response_headers=None,
    content_type=None,
    content_length=None,
    duration_ms=None,
    is_successful=None,
    metadata=None,
):
    """
    Mark a response as invalid while retaining its sanitized raw body.
    """
    response = get_payment_provider_api_response_or_raise(response_id)

    updates = {
        "status": RESPONSE_STATUS_INVALID,
        "response_payload": None,
    }

    if response_body is not None:
        updates["response_body"] = response_body

    if received_at is not None:
        updates["received_at"] = received_at

    if http_status_code is not None or response.http_status_code is not None:
        updates["http_status_code"] = http_status_code

    if response_headers is not None:
        updates["response_headers"] = response_headers

    if content_type is not None:
        updates["content_type"] = content_type

    if content_length is not None:
        updates["content_length"] = content_length

    if duration_ms is not None:
        updates["duration_ms"] = duration_ms

    if is_successful is not None or response.is_successful is not None:
        updates["is_successful"] = is_successful

    if metadata is not None:
        updates["metadata"] = metadata

    return update_payment_provider_api_response(
        response.pk,
        updates=updates,
    )


@transaction.atomic
def delete_payment_provider_api_response(response_id):
    """
    Delete a response record.

    The related API request is retained. The model's PROTECT relationship
    prevents deleting the request while the response exists.
    """
    if not response_id:
        return False

    response = (
        PaymentProviderAPIResponse.objects.select_for_update()
        .filter(pk=response_id)
        .first()
    )
    if response is None:
        return False

    response.delete()
    return True


def get_or_create_payment_provider_api_response(
    *,
    api_request,
    defaults=None,
):
    """
    Return the response for a request, creating it when absent.

    This operation is idempotent with respect to the one-to-one API request
    relationship. Defaults must contain fields accepted by the response
    model, excluding api_request.
    """
    if api_request is None or not getattr(api_request, "pk", None):
        raise ValidationError(
            {"api_request": "A saved API request is required."}
        )

    defaults = defaults or {}
    if not isinstance(defaults, dict):
        raise ValidationError(
            {"defaults": "Defaults must be supplied as a dictionary."}
        )

    invalid_fields = set(defaults) - UPDATABLE_RESPONSE_FIELDS
    if invalid_fields:
        raise ValidationError(
            {
                "defaults": (
                    "Unsupported response fields: "
                    + ", ".join(sorted(invalid_fields))
                )
            }
        )

    existing_response = get_payment_provider_api_response_by_api_request_id(
        api_request.pk
    )
    if existing_response is not None:
        return existing_response, False

    response = PaymentProviderAPIResponse(
        api_request=api_request,
        **defaults,
    )

    try:
        with transaction.atomic():
            response = _save_response(response)
    except ValidationError:
        existing_response = get_payment_provider_api_response_by_api_request_id(
            api_request.pk
        )
        if existing_response is not None:
            return existing_response, False
        raise

    return response, True


def retrieve_payment_provider_api_response(response_id):
    """Return a response by ID, or None when it does not exist."""
    return get_payment_provider_api_response_by_id(response_id)


def retrieve_payment_provider_api_response_or_raise(response_id):
    """Return a response by ID or raise its model DoesNotExist exception."""
    return get_payment_provider_api_response_or_raise(response_id)


def retrieve_payment_provider_api_response_for_request(api_request_id):
    """Return the response for a request, or None when it does not exist."""
    return get_payment_provider_api_response_by_api_request_id(
        api_request_id
    )


def retrieve_payment_provider_api_response_for_request_or_raise(
    api_request_id,
):
    """Return the response for a request or raise DoesNotExist."""
    return get_payment_provider_api_response_for_request_or_raise(
        api_request_id
    )