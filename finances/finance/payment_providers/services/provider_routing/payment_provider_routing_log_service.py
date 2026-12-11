from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils.translation import gettext_lazy as _

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_log import (
    PaymentProviderRoutingLog,
)
from core.finance.payment_providers.selectors.provider_routing.payment_provider_routing_log_selector import (
    count_payment_provider_routing_logs,
    get_failed_payment_provider_routing_logs,
    get_first_payment_provider_routing_log,
    get_latest_payment_provider_routing_log,
    get_payment_provider_routing_log,
    get_payment_provider_routing_log_ids,
    get_payment_provider_routing_log_queryset,
    get_payment_provider_routing_log_values,
    get_payment_provider_routing_log_values_list,
    get_payment_provider_routing_logs,
    get_payment_provider_routing_logs_by_configuration,
    get_payment_provider_routing_logs_by_decision,
    get_payment_provider_routing_logs_by_duration_range,
    get_payment_provider_routing_logs_by_environment,
    get_payment_provider_routing_logs_by_ids,
    get_payment_provider_routing_logs_by_priority_range,
    get_payment_provider_routing_logs_by_provider,
    get_payment_provider_routing_logs_by_rule,
    get_payment_provider_routing_logs_by_selection_status,
    get_payment_provider_routing_logs_by_transaction,
    get_payment_provider_routing_logs_created_between,
    get_payment_provider_routing_logs_evaluated_between,
    get_payment_provider_routing_logs_for_transaction_audit,
    get_payment_provider_routing_logs_with_errors,
    get_pending_payment_provider_routing_logs,
    get_recent_payment_provider_routing_logs,
    get_successful_payment_provider_routing_logs,
    payment_provider_routing_log_exists,
    payment_provider_routing_logs_exist_for_transaction,
    search_payment_provider_routing_logs,
)


MUTABLE_LOG_FIELDS = {
    "decision",
    "selection_status",
    "priority",
    "reason",
    "error_code",
    "error_message",
    "evaluation_duration_ms",
    "evaluated_at",
    "metadata",
}


def _normalize_uuid(value: Any, field_name: str = "id") -> UUID:
    """Normalize a UUID value or raise a field-specific validation error."""
    if isinstance(value, bool) or value is None:
        raise ValidationError(
            {field_name: _("A valid UUID is required.")}
        )

    if isinstance(value, UUID):
        return value

    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError(
            {field_name: _("A valid UUID is required.")}
        )


def _normalize_uuid_list(
    values: Any,
    field_name: str = "ids",
) -> list[UUID]:
    """Normalize a non-empty collection of unique UUID values."""
    if isinstance(values, (str, UUID)):
        values = [values]

    if not isinstance(values, (list, tuple, set)):
        raise ValidationError(
            {field_name: _("A list of UUID values is required.")}
        )

    if not values:
        raise ValidationError(
            {field_name: _("At least one UUID value is required.")}
        )

    normalized = [
        _normalize_uuid(value, field_name)
        for value in values
    ]

    if len(normalized) != len(set(normalized)):
        raise ValidationError(
            {field_name: _("Duplicate UUID values are not allowed.")}
        )

    return normalized


def _validate_non_negative_integer(
    value: Any,
    field_name: str,
    *,
    allow_none: bool = False,
) -> int | None:
    """Validate a non-negative integer without accepting booleans or floats."""
    if value is None and allow_none:
        return None

    if isinstance(value, bool):
        raise ValidationError(
            {field_name: _("A non-negative integer is required.")}
        )

    if isinstance(value, int):
        normalized = value
    elif isinstance(value, str):
        value = value.strip()
        if not value or not value.isdecimal():
            raise ValidationError(
                {field_name: _("A non-negative integer is required.")}
            )
        normalized = int(value)
    else:
        raise ValidationError(
            {field_name: _("A non-negative integer is required.")}
        )

    if normalized < 0:
        raise ValidationError(
            {field_name: _("This value cannot be negative.")}
        )

    return normalized


def _validate_choice(value: Any, choices: list, field_name: str) -> str:
    """Validate a model TextChoices value."""
    normalized = str(value).strip() if value is not None else ""

    if normalized not in choices:
        raise ValidationError(
            {field_name: _("Select a valid choice.")}
        )

    return normalized


def _normalize_diagnostic_text(value: Any, field_name: str) -> str:
    """Normalize optional diagnostic text fields."""
    if value is None:
        return ""

    if not isinstance(value, str):
        raise ValidationError(
            {field_name: _("A text value is required.")}
        )

    return value.strip()


def _validate_metadata(value: Any) -> dict:
    """Ensure metadata is a JSON object."""
    if value is None or not isinstance(value, dict):
        raise ValidationError(
            {"metadata": _("Routing log metadata must be a JSON object.")}
        )

    return value


def _validate_log_data(
    data: dict,
    *,
    partial: bool = False,
) -> dict:
    """Validate and normalize mutable routing-log field values."""
    if not isinstance(data, dict):
        raise ValidationError(
            _("Routing log data must be supplied as a dictionary.")
        )

    unknown_fields = set(data) - MUTABLE_LOG_FIELDS
    if unknown_fields:
        raise ValidationError(
            {
                field: _("This field cannot be changed through the routing log service.")
                for field in sorted(unknown_fields)
            }
        )

    validated = {}

    if "decision" in data:
        validated["decision"] = _validate_choice(
            data["decision"],
            PaymentProviderRoutingLog.Decision.values,
            "decision",
        )
    elif not partial:
        raise ValidationError(
            {"decision": _("A routing decision is required.")}
        )

    if "selection_status" in data:
        validated["selection_status"] = _validate_choice(
            data["selection_status"],
            PaymentProviderRoutingLog.SelectionStatus.values,
            "selection_status",
        )

    if "priority" in data:
        validated["priority"] = _validate_non_negative_integer(
            data["priority"],
            "priority",
            allow_none=True,
        )

    if "evaluation_duration_ms" in data:
        validated["evaluation_duration_ms"] = _validate_non_negative_integer(
            data["evaluation_duration_ms"],
            "evaluation_duration_ms",
            allow_none=True,
        )

    for field_name in ("reason", "error_code", "error_message"):
        if field_name in data:
            validated[field_name] = _normalize_diagnostic_text(
                data[field_name],
                field_name,
            )

    if "metadata" in data:
        validated["metadata"] = _validate_metadata(data["metadata"])

    if "evaluated_at" in data:
        evaluated_at = data["evaluated_at"]
        if not isinstance(evaluated_at, datetime):
            raise ValidationError(
                {"evaluated_at": _("A valid evaluation datetime is required.")}
            )
        validated["evaluated_at"] = evaluated_at

    return validated


def _save_log(log: PaymentProviderRoutingLog) -> PaymentProviderRoutingLog:
    """Validate and persist a routing log, translating database conflicts."""
    try:
        log.full_clean()
        log.save()
    except IntegrityError as exc:
        raise ValidationError(
            _("The routing log could not be saved because of a database constraint.")
        ) from exc

    return log


def _get_log_for_update(log_id: Any) -> PaymentProviderRoutingLog:
    """Retrieve and lock a routing log for a mutation."""
    normalized_id = _normalize_uuid(log_id, "log_id")

    log = (
        PaymentProviderRoutingLog.objects.select_for_update()
        .select_related(
            "transaction",
            "transaction__provider",
            "routing_configuration",
            "routing_configuration__provider",
            "routing_rule",
        )
        .filter(pk=normalized_id)
        .first()
    )

    if log is None:
        raise ValidationError(
            {"log_id": _("The requested payment provider routing log does not exist.")}
        )

    return log


@transaction.atomic
def create_payment_provider_routing_log(
    *,
    transaction_id: Any,
    routing_configuration_id: Any,
    decision: str,
    routing_rule_id: Any = None,
    **kwargs,
) -> PaymentProviderRoutingLog:
    """
    Create an auditable record of a payment-provider routing decision.

    Transaction, configuration, and optional rule relationships are validated
    by the model before persistence.
    """
    normalized_transaction_id = _normalize_uuid(
        transaction_id,
        "transaction_id",
    )
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
        "routing_configuration_id",
    )

    normalized_rule_id = (
        _normalize_uuid(routing_rule_id, "routing_rule_id")
        if routing_rule_id is not None
        else None
    )

    validated_data = _validate_log_data(
        {"decision": decision, **kwargs},
    )

    log = PaymentProviderRoutingLog(
        transaction_id=normalized_transaction_id,
        routing_configuration_id=normalized_configuration_id,
        routing_rule_id=normalized_rule_id,
        **validated_data,
    )

    return _save_log(log)


@transaction.atomic
def update_payment_provider_routing_log(
    log_id: Any,
    **kwargs,
) -> PaymentProviderRoutingLog:
    """
    Update mutable outcome and diagnostic fields on a routing log.

    The transaction, routing configuration, routing rule, identifier, and
    creation timestamp are intentionally immutable because they form part
    of the audit record's original routing context.
    """
    if not kwargs:
        raise ValidationError(
            _("At least one routing log field must be supplied for update.")
        )

    validated_data = _validate_log_data(kwargs, partial=True)
    log = _get_log_for_update(log_id)

    for field_name, value in validated_data.items():
        setattr(log, field_name, value)

    return _save_log(log)


@transaction.atomic
def delete_payment_provider_routing_log(log_id: Any) -> bool:
    """
    Delete a routing log by UUID.

    Deletion is explicit because routing logs are audit records and should
    not normally be removed during routine routing operations.
    """
    log = _get_log_for_update(log_id)
    log.delete()
    return True


@transaction.atomic
def bulk_create_payment_provider_routing_logs(
    log_entries: list[dict],
) -> list[PaymentProviderRoutingLog]:
    """
    Create multiple routing logs atomically.

    Each record is validated and saved individually so model validation,
    relationship checks, and save hooks are consistently applied.
    """
    if not isinstance(log_entries, (list, tuple)) or not log_entries:
        raise ValidationError(
            {"log_entries": _("A non-empty list of routing log entries is required.")}
        )

    created_logs = []

    for index, entry in enumerate(log_entries):
        if not isinstance(entry, dict):
            raise ValidationError(
                {
                    "log_entries": _(
                        "Routing log entry at position %(position)s must be a dictionary."
                    ) % {"position": index}
                }
            )

        entry_data = dict(entry)

        try:
            transaction_id = entry_data.pop("transaction_id")
            routing_configuration_id = entry_data.pop(
                "routing_configuration_id"
            )
            decision = entry_data.pop("decision")
        except KeyError as exc:
            raise ValidationError(
                {
                    "log_entries": _(
                        "Each entry must include transaction_id, "
                        "routing_configuration_id, and decision."
                    )
                }
            ) from exc

        routing_rule_id = entry_data.pop("routing_rule_id", None)

        try:
            log = create_payment_provider_routing_log(
                transaction_id=transaction_id,
                routing_configuration_id=routing_configuration_id,
                routing_rule_id=routing_rule_id,
                decision=decision,
                **entry_data,
            )
        except ValidationError as exc:
            raise ValidationError(
                {
                    "log_entries": _(
                        "Routing log entry at position %(position)s is invalid: %(errors)s"
                    ) % {
                        "position": index,
                        "errors": exc.message_dict
                        if hasattr(exc, "message_dict")
                        else exc.messages,
                    }
                }
            ) from exc

        created_logs.append(log)

    return created_logs


@transaction.atomic
def bulk_update_payment_provider_routing_logs(
    log_ids: Any,
    **kwargs,
) -> list[PaymentProviderRoutingLog]:
    """
    Apply the same mutable field updates to multiple routing logs atomically.

    All records are locked and validated before the operation completes.
    """
    normalized_ids = _normalize_uuid_list(log_ids, "log_ids")

    if not kwargs:
        raise ValidationError(
            _("At least one routing log field must be supplied for update.")
        )

    validated_data = _validate_log_data(kwargs, partial=True)

    logs = list(
        PaymentProviderRoutingLog.objects.select_for_update()
        .select_related(
            "transaction",
            "routing_configuration",
            "routing_rule",
        )
        .filter(pk__in=normalized_ids)
    )

    found_ids = {log.pk for log in logs}
    missing_ids = set(normalized_ids) - found_ids

    if missing_ids:
        raise ValidationError(
            {
                "log_ids": _(
                    "One or more requested payment provider routing logs do not exist."
                )
            }
        )

    for log in logs:
        for field_name, value in validated_data.items():
            setattr(log, field_name, value)

        _save_log(log)

    return logs


@transaction.atomic
def bulk_delete_payment_provider_routing_logs(log_ids: Any) -> int:
    """Delete multiple routing logs atomically after validating their IDs."""
    normalized_ids = _normalize_uuid_list(log_ids, "log_ids")

    logs = list(
        PaymentProviderRoutingLog.objects.select_for_update().filter(
            pk__in=normalized_ids
        )
    )

    found_ids = {log.pk for log in logs}
    if found_ids != set(normalized_ids):
        raise ValidationError(
            {
                "log_ids": _(
                    "One or more requested payment provider routing logs do not exist."
                )
            }
        )

    deleted_count, _ = PaymentProviderRoutingLog.objects.filter(
        pk__in=normalized_ids
    ).delete()

    return deleted_count


@transaction.atomic
def update_payment_provider_routing_log_outcome(
    log_id: Any,
    *,
    decision: str | None = None,
    selection_status: str,
    reason: str | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
    evaluation_duration_ms: int | None = None,
    metadata: dict | None = None,
) -> PaymentProviderRoutingLog:
    """
    Record the evaluated outcome of a routing log.

    This operation is useful when a routing evaluation was initially
    recorded with a pending selection status and its result is now known.
    """
    update_data = {"selection_status": selection_status}

    if decision is not None:
        update_data["decision"] = decision

    if reason is not None:
        update_data["reason"] = reason

    if error_code is not None:
        update_data["error_code"] = error_code

    if error_message is not None:
        update_data["error_message"] = error_message

    if evaluation_duration_ms is not None:
        update_data["evaluation_duration_ms"] = evaluation_duration_ms

    if metadata is not None:
        update_data["metadata"] = metadata

    return update_payment_provider_routing_log(
        log_id,
        **update_data,
    )


@transaction.atomic
def mark_payment_provider_routing_log_failed(
    log_id: Any,
    *,
    error_code: str = "",
    error_message: str = "",
    reason: str = "",
    evaluation_duration_ms: int | None = None,
    metadata: dict | None = None,
) -> PaymentProviderRoutingLog:
    """Mark a routing log as failed with the required diagnostic information."""
    if not any(
        isinstance(value, str) and value.strip()
        for value in (error_code, error_message, reason)
    ):
        raise ValidationError(
            {
                "error_message": _(
                    "A failed routing decision must include an error code, "
                    "error message, or reason."
                )
            }
        )

    update_data = {
        "decision": PaymentProviderRoutingLog.Decision.FAILED,
        "selection_status": PaymentProviderRoutingLog.SelectionStatus.ERROR,
        "error_code": error_code,
        "error_message": error_message,
        "reason": reason,
    }

    if evaluation_duration_ms is not None:
        update_data["evaluation_duration_ms"] = evaluation_duration_ms

    if metadata is not None:
        update_data["metadata"] = metadata

    return update_payment_provider_routing_log(
        log_id,
        **update_data,
    )


@transaction.atomic
def mark_payment_provider_routing_log_selected(
    log_id: Any,
    *,
    reason: str = "",
    evaluation_duration_ms: int | None = None,
    metadata: dict | None = None,
) -> PaymentProviderRoutingLog:
    """Mark a routing log as successfully selected and routed."""
    update_data = {
        "decision": PaymentProviderRoutingLog.Decision.ROUTED,
        "selection_status": PaymentProviderRoutingLog.SelectionStatus.SELECTED,
        "reason": reason,
    }

    if evaluation_duration_ms is not None:
        update_data["evaluation_duration_ms"] = evaluation_duration_ms

    if metadata is not None:
        update_data["metadata"] = metadata

    return update_payment_provider_routing_log(
        log_id,
        **update_data,
    )


@transaction.atomic
def mark_payment_provider_routing_log_pending(
    log_id: Any,
    *,
    reason: str = "",
    metadata: dict | None = None,
) -> PaymentProviderRoutingLog:
    """Mark a routing log as awaiting a final selection outcome."""
    update_data = {
        "selection_status": PaymentProviderRoutingLog.SelectionStatus.PENDING,
        "reason": reason,
    }

    if metadata is not None:
        update_data["metadata"] = metadata

    return update_payment_provider_routing_log(
        log_id,
        **update_data,
    )


def get_payment_provider_routing_log_or_raise(
    log_id: Any,
) -> PaymentProviderRoutingLog:
    """Retrieve a routing log or raise a validation error when absent."""
    normalized_id = _normalize_uuid(log_id, "log_id")
    log = get_payment_provider_routing_log(normalized_id)

    if log is None:
        raise ValidationError(
            {"log_id": _("The requested payment provider routing log does not exist.")}
        )

    return log


def get_payment_provider_routing_logs_or_raise(
    log_ids: Any,
):
    """Retrieve routing logs by UUID and require every requested record to exist."""
    normalized_ids = _normalize_uuid_list(log_ids, "log_ids")
    logs = get_payment_provider_routing_logs_by_ids(normalized_ids)

    found_ids = set(logs.values_list("id", flat=True))
    if found_ids != set(normalized_ids):
        raise ValidationError(
            {"log_ids": _("One or more requested routing logs do not exist.")}
        )

    return logs


def get_payment_provider_routing_logs_for_transaction_or_raise(
    transaction_id: Any,
    *,
    decision: str | None = None,
    selection_status: str | None = None,
    order_by: Any = None,
):
    """Retrieve routing logs for a validated transaction UUID."""
    normalized_id = _normalize_uuid(transaction_id, "transaction_id")

    return get_payment_provider_routing_logs_by_transaction(
        normalized_id,
        decision=decision,
        selection_status=selection_status,
        order_by=order_by,
    )


def validate_payment_provider_routing_log_data(
    data: dict,
    *,
    partial: bool = False,
) -> dict:
    """Expose service-level validation for routing-log mutable field data."""
    return _validate_log_data(data, partial=partial)


def validate_payment_provider_routing_log_relationships(
    *,
    transaction_id: Any,
    routing_configuration_id: Any,
    routing_rule_id: Any = None,
) -> PaymentProviderRoutingLog:
    """
    Validate the routing relationships without persisting a routing log.

    The returned unsaved instance has passed the model's relationship and
    field validation using a valid placeholder decision.
    """
    normalized_transaction_id = _normalize_uuid(
        transaction_id,
        "transaction_id",
    )
    normalized_configuration_id = _normalize_uuid(
        routing_configuration_id,
        "routing_configuration_id",
    )
    normalized_rule_id = (
        _normalize_uuid(routing_rule_id, "routing_rule_id")
        if routing_rule_id is not None
        else None
    )

    log = PaymentProviderRoutingLog(
        transaction_id=normalized_transaction_id,
        routing_configuration_id=normalized_configuration_id,
        routing_rule_id=normalized_rule_id,
        decision=PaymentProviderRoutingLog.Decision.ROUTED,
        selection_status=PaymentProviderRoutingLog.SelectionStatus.PENDING,
        metadata={},
    )

    log.full_clean()
    return log