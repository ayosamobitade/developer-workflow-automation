from datetime import timedelta

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization import (
    PaymentMethodSynchronization,
)
from core.finance.payment_methods.selectors.audit_and_synchronization.payment_method_synchronization_selector import (
    get_due_payment_method_synchronizations,
    get_failed_payment_method_synchronizations,
    get_payment_method_synchronization_by_id,
    get_payment_method_synchronization_by_key,
    get_payment_method_synchronization_by_provider_reference,
    get_payment_method_synchronization_queryset,
    get_payment_method_synchronization_logs_queryset,
    get_payment_method_synchronizations,
    get_payment_method_synchronizations_for_payment_method,
    get_payment_method_synchronizations_for_provider,
    get_payment_method_synchronizations_with_errors,
    get_pending_payment_method_synchronizations,
    get_retryable_payment_method_synchronizations,
    get_running_payment_method_synchronizations,
    get_terminal_payment_method_synchronizations,
)


DEFAULT_RETRY_BASE_SECONDS = 60
DEFAULT_RETRY_MAX_SECONDS = 3600
DEFAULT_ERROR_MESSAGE_LENGTH = 2000


def _record_synchronization_log(
    synchronization,
    *,
    event_type,
    outcome=None,
    severity=None,
    attempt_number=None,
    correlation_id=None,
    provider_event_reference=None,
    message=None,
    metadata=None,
    occurred_at=None,
):
    """
    Persist a synchronization lifecycle event.

    The log model is imported lazily so that ordinary synchronization
    operations do not introduce a module-level dependency on the log model.
    Field values are mapped against the model's actual field definitions.
    """
    from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization_log import (
        PaymentMethodSynchronizationLog,
    )

    model = PaymentMethodSynchronizationLog
    available_fields = {
        field.name: field
        for field in model._meta.concrete_fields
    }

    values = {
        "synchronization": synchronization,
        "synchronization_id": synchronization.pk,
        "event_type": event_type,
        "outcome": outcome,
        "severity": severity,
        "status": synchronization.status,
        "attempt_number": attempt_number,
        "correlation_id": correlation_id,
        "provider_event_reference": provider_event_reference,
        "message": message,
        "description": message,
        "metadata": metadata or {},
        "event_metadata": metadata or {},
        "occurred_at": occurred_at or timezone.now(),
    }

    kwargs = {}
    for name, value in values.items():
        if value is None:
            continue

        field_name = name.removesuffix("_id")
        if name in available_fields:
            kwargs[name] = value
        elif field_name in available_fields and name.endswith("_id"):
            kwargs[field_name] = value

    for field_name, field in available_fields.items():
        if field_name in kwargs or field.primary_key:
            continue
        if field.auto_created or field.null or field.has_default():
            continue
        if field_name in {"created_at", "updated_at"}:
            continue

        if field.choices:
            choices = list(field.choices)
            if choices:
                kwargs[field_name] = choices[0][0]
                continue

        if field.get_internal_type() in {
            "CharField",
            "TextField",
        }:
            kwargs[field_name] = ""
        elif field.get_internal_type() in {
            "IntegerField",
            "PositiveIntegerField",
            "PositiveSmallIntegerField",
            "BigIntegerField",
        }:
            kwargs[field_name] = 0
        elif field.get_internal_type() == "JSONField":
            kwargs[field_name] = {}
        elif field.get_internal_type() == "BooleanField":
            kwargs[field_name] = False

    log = model(**kwargs)
    log.full_clean()
    log.save()
    return log


def _get_locked_synchronization(synchronization_id):
    try:
        return (
            PaymentMethodSynchronization.objects.select_for_update()
            .select_related(
                "payment_method",
                "provider",
                "provider_reference",
            )
            .get(pk=synchronization_id)
        )
    except PaymentMethodSynchronization.DoesNotExist:
        return None


def _normalize_metadata(metadata, field_name):
    if metadata is None:
        return {}

    if not isinstance(metadata, dict):
        raise ValidationError(
            {field_name: "Metadata must be a dictionary."}
        )

    return metadata


def _sanitize_error_message(message):
    if message is None:
        return ""

    value = str(message).strip()
    return value[:DEFAULT_ERROR_MESSAGE_LENGTH]


def _calculate_retry_time(
    attempt_count,
    *,
    base_seconds=DEFAULT_RETRY_BASE_SECONDS,
    maximum_seconds=DEFAULT_RETRY_MAX_SECONDS,
):
    base_seconds = max(1, int(base_seconds))
    maximum_seconds = max(base_seconds, int(maximum_seconds))
    exponent = max(0, int(attempt_count) - 1)
    delay = min(base_seconds * (2 ** exponent), maximum_seconds)
    return timezone.now() + timedelta(seconds=delay)


def _validate_transition(synchronization, allowed_statuses, action):
    if synchronization.status not in allowed_statuses:
        raise ValidationError(
            {
                "status": (
                    f"Cannot {action} a synchronization with status "
                    f"'{synchronization.status}'."
                )
            }
        )


def create_payment_method_synchronization(
    *,
    payment_method,
    provider,
    resource_type=PaymentMethodSynchronization.ResourceType.PAYMENT_METHOD,
    direction=PaymentMethodSynchronization.Direction.BIDIRECTIONAL,
    trigger=PaymentMethodSynchronization.Trigger.AUTOMATIC,
    provider_reference=None,
    synchronization_key="",
    provider_resource_reference="",
    maximum_attempts=5,
    is_enabled=True,
    provider_metadata=None,
    synchronization_metadata=None,
    correlation_id=None,
):
    """
    Create a synchronization relationship.

    The model's unique constraint makes the payment method, provider,
    resource type, and direction combination unique. A supplied
    synchronization key is also checked for an existing matching record.
    """
    if not payment_method or not provider:
        raise ValidationError(
            "Both a payment method and provider are required."
        )

    if provider_reference is not None:
        if provider_reference.provider_id != provider.pk:
            raise ValidationError(
                {
                    "provider_reference": (
                        "The provider reference must belong to the selected provider."
                    )
                }
            )

    synchronization_key = (synchronization_key or "").strip()

    with transaction.atomic():
        if synchronization_key:
            existing = get_payment_method_synchronization_by_key(
                synchronization_key,
                provider_id=provider.pk,
                payment_method_id=payment_method.pk,
                select_related=False,
            )
            if existing:
                return existing, False

        synchronization = PaymentMethodSynchronization(
            payment_method=payment_method,
            provider=provider,
            provider_reference=provider_reference,
            resource_type=resource_type,
            direction=direction,
            trigger=trigger,
            status=(
                PaymentMethodSynchronization.Status.PENDING
                if is_enabled
                else PaymentMethodSynchronization.Status.DISABLED
            ),
            is_enabled=is_enabled,
            synchronization_key=synchronization_key,
            provider_resource_reference=(
                provider_resource_reference or ""
            ),
            maximum_attempts=maximum_attempts,
            provider_metadata=_normalize_metadata(
                provider_metadata,
                "provider_metadata",
            ),
            synchronization_metadata=_normalize_metadata(
                synchronization_metadata,
                "synchronization_metadata",
            ),
        )

        try:
            synchronization.save()
        except IntegrityError:
            if synchronization_key:
                existing = get_payment_method_synchronization_by_key(
                    synchronization_key,
                    provider_id=provider.pk,
                    payment_method_id=payment_method.pk,
                    select_related=False,
                )
                if existing:
                    return existing, False
            raise

        _record_synchronization_log(
            synchronization,
            event_type="CREATED",
            outcome="SUCCESS",
            severity="INFO",
            correlation_id=correlation_id,
            message="Payment method synchronization created.",
        )

        return synchronization, True


def get_payment_method_synchronization(synchronization_id):
    return get_payment_method_synchronization_by_id(
        synchronization_id
    )


def get_payment_method_synchronization_by_synchronization_key(
    synchronization_key,
    *,
    provider_id=None,
    payment_method_id=None,
):
    return get_payment_method_synchronization_by_key(
        synchronization_key,
        provider_id=provider_id,
        payment_method_id=payment_method_id,
    )


def get_payment_method_synchronization_by_resource_reference(
    provider_resource_reference,
    *,
    provider_id=None,
    resource_type=None,
):
    return get_payment_method_synchronization_by_provider_reference(
        provider_resource_reference,
        provider_id=provider_id,
        resource_type=resource_type,
    )


def list_payment_method_synchronizations(**filters):
    return get_payment_method_synchronizations(**filters)


def list_payment_method_synchronizations_for_payment_method(
    payment_method_id,
    **filters,
):
    return get_payment_method_synchronizations_for_payment_method(
        payment_method_id,
        **filters,
    )


def list_payment_method_synchronizations_for_provider(
    provider_id,
    **filters,
):
    return get_payment_method_synchronizations_for_provider(
        provider_id,
        **filters,
    )


def list_pending_payment_method_synchronizations(**filters):
    return get_pending_payment_method_synchronizations(**filters)


def list_running_payment_method_synchronizations(**filters):
    return get_running_payment_method_synchronizations(**filters)


def list_retryable_payment_method_synchronizations(**filters):
    return get_retryable_payment_method_synchronizations(**filters)


def list_due_payment_method_synchronizations(
    *,
    provider_id=None,
    payment_method_id=None,
    resource_type=None,
    direction=None,
    limit=None,
    select_related=True,
):
    """
    Return due synchronizations without relying on the selector's
    retry filters, which currently reference an undefined models_f helper.
    """
    now = timezone.now()
    queryset = PaymentMethodSynchronization.objects.filter(
        is_enabled=True,
        attempt_count__lt=F("maximum_attempts"),
    ).exclude(
        status__in=PaymentMethodSynchronization.NON_RETRYABLE_STATUSES
    ).filter(
        Q(next_attempt_at__isnull=True)
        | Q(next_attempt_at__lte=now)
    )

    if provider_id is not None:
        queryset = queryset.filter(provider_id=provider_id)
    if payment_method_id is not None:
        queryset = queryset.filter(payment_method_id=payment_method_id)
    if resource_type is not None:
        queryset = queryset.filter(resource_type=resource_type)
    if direction is not None:
        queryset = queryset.filter(direction=direction)

    if select_related:
        queryset = queryset.select_related(
            "payment_method",
            "provider",
            "provider_reference",
        )

    queryset = queryset.order_by(
        "next_attempt_at",
        "updated_at",
        "id",
    )

    if limit is not None:
        queryset = queryset[:max(0, int(limit))]

    return queryset


def list_failed_payment_method_synchronizations(**filters):
    return get_failed_payment_method_synchronizations(**filters)


def list_terminal_payment_method_synchronizations(**filters):
    return get_terminal_payment_method_synchronizations(**filters)


def list_payment_method_synchronizations_with_errors(**filters):
    return get_payment_method_synchronizations_with_errors(**filters)


def list_payment_method_synchronization_logs(
    synchronization_id,
    **filters,
):
    return get_payment_method_synchronization_logs_queryset(
        synchronization_id,
        **filters,
    )


def update_payment_method_synchronization(
    synchronization_id,
    *,
    provider_reference=None,
    provider_reference_supplied=False,
    synchronization_key=None,
    provider_resource_reference=None,
    maximum_attempts=None,
    is_enabled=None,
    trigger=None,
    provider_metadata=None,
    synchronization_metadata=None,
    correlation_id=None,
):
    """
    Update mutable synchronization configuration.

    Lifecycle timestamps, attempt counters, and lifecycle status are
    intentionally managed by dedicated transition functions.
    """
    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        if synchronization.is_running:
            raise ValidationError(
                "A running synchronization cannot be reconfigured."
            )

        if provider_reference_supplied:
            if (
                provider_reference is not None
                and provider_reference.provider_id != synchronization.provider_id
            ):
                raise ValidationError(
                    {
                        "provider_reference": (
                            "The provider reference must belong to the selected provider."
                        )
                    }
                )
            synchronization.provider_reference = provider_reference

        if synchronization_key is not None:
            synchronization.synchronization_key = synchronization_key

        if provider_resource_reference is not None:
            synchronization.provider_resource_reference = (
                provider_resource_reference
            )

        if maximum_attempts is not None:
            synchronization.maximum_attempts = maximum_attempts

        if trigger is not None:
            synchronization.trigger = trigger

        if provider_metadata is not None:
            synchronization.provider_metadata = _normalize_metadata(
                provider_metadata,
                "provider_metadata",
            )

        if synchronization_metadata is not None:
            synchronization.synchronization_metadata = _normalize_metadata(
                synchronization_metadata,
                "synchronization_metadata",
            )

        if is_enabled is not None:
            synchronization.is_enabled = bool(is_enabled)
            if synchronization.is_enabled:
                if synchronization.status == PaymentMethodSynchronization.Status.DISABLED:
                    synchronization.status = PaymentMethodSynchronization.Status.PENDING
            else:
                synchronization.status = PaymentMethodSynchronization.Status.DISABLED
                synchronization.next_attempt_at = None

        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="UPDATED",
            outcome="SUCCESS",
            severity="INFO",
            correlation_id=correlation_id,
            message="Payment method synchronization configuration updated.",
        )

        return synchronization


def start_payment_method_synchronization(
    synchronization_id,
    *,
    trigger=None,
    force=False,
    correlation_id=None,
):
    """
    Atomically claim a synchronization and start its next attempt.

    Row locking prevents concurrent workers from starting the same
    synchronization simultaneously.
    """
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        if not synchronization.is_enabled:
            raise ValidationError(
                "Synchronization is disabled."
            )

        if synchronization.status == PaymentMethodSynchronization.Status.IN_PROGRESS:
            raise ValidationError(
                "Synchronization is already in progress."
            )

        if not synchronization.has_attempts_remaining:
            raise ValidationError(
                "The maximum number of synchronization attempts has been reached."
            )

        if synchronization.status in (
            PaymentMethodSynchronization.Status.SUCCEEDED,
            PaymentMethodSynchronization.Status.CANCELLED,
            PaymentMethodSynchronization.Status.DISABLED,
        ):
            raise ValidationError(
                "This synchronization status does not permit another attempt."
            )

        if (
            not force
            and synchronization.next_attempt_at is not None
            and synchronization.next_attempt_at > now
        ):
            raise ValidationError(
                {
                    "next_attempt_at": (
                        "The next synchronization attempt is not due yet."
                    )
                }
            )

        synchronization.attempt_count += 1
        synchronization.last_attempted_at = now
        synchronization.started_at = now
        synchronization.completed_at = None
        synchronization.next_attempt_at = None
        synchronization.status = (
            PaymentMethodSynchronization.Status.IN_PROGRESS
        )
        synchronization.trigger = (
            trigger
            or (
                PaymentMethodSynchronization.Trigger.RETRY
                if synchronization.attempt_count > 1
                else PaymentMethodSynchronization.Trigger.AUTOMATIC
            )
        )
        synchronization.last_error_code = ""
        synchronization.last_error_message = ""
        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="ATTEMPT_STARTED",
            outcome="STARTED",
            severity="INFO",
            attempt_number=synchronization.attempt_count,
            correlation_id=correlation_id,
            message="Payment method synchronization attempt started.",
            occurred_at=now,
        )

        return synchronization


def mark_payment_method_synchronization_succeeded(
    synchronization_id,
    *,
    provider_resource_reference=None,
    provider_metadata=None,
    synchronization_metadata=None,
    correlation_id=None,
    provider_event_reference=None,
):
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        _validate_transition(
            synchronization,
            {PaymentMethodSynchronization.Status.IN_PROGRESS},
            "mark successful",
        )

        if provider_resource_reference is not None:
            synchronization.provider_resource_reference = (
                provider_resource_reference
            )

        if provider_metadata is not None:
            synchronization.provider_metadata = _normalize_metadata(
                provider_metadata,
                "provider_metadata",
            )

        if synchronization_metadata is not None:
            synchronization.synchronization_metadata = _normalize_metadata(
                synchronization_metadata,
                "synchronization_metadata",
            )

        synchronization.status = (
            PaymentMethodSynchronization.Status.SUCCEEDED
        )
        synchronization.last_succeeded_at = now
        synchronization.completed_at = now
        synchronization.next_attempt_at = None
        synchronization.last_error_code = ""
        synchronization.last_error_message = ""
        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="SUCCEEDED",
            outcome="SUCCESS",
            severity="INFO",
            attempt_number=synchronization.attempt_count,
            correlation_id=correlation_id,
            provider_event_reference=provider_event_reference,
            message="Payment method synchronization completed successfully.",
            occurred_at=now,
        )

        return synchronization


def mark_payment_method_synchronization_failed(
    synchronization_id,
    *,
    error_code="",
    error_message="",
    retry=True,
    retry_base_seconds=DEFAULT_RETRY_BASE_SECONDS,
    retry_max_seconds=DEFAULT_RETRY_MAX_SECONDS,
    provider_metadata=None,
    correlation_id=None,
    provider_event_reference=None,
):
    """
    Mark the active attempt as failed.

    Failed synchronizations remain retryable while enabled and below
    their configured attempt limit. A retry timestamp is only assigned
    when retry is requested and another attempt is permitted.
    """
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        _validate_transition(
            synchronization,
            {PaymentMethodSynchronization.Status.IN_PROGRESS},
            "mark failed",
        )

        if provider_metadata is not None:
            synchronization.provider_metadata = _normalize_metadata(
                provider_metadata,
                "provider_metadata",
            )

        synchronization.status = PaymentMethodSynchronization.Status.FAILED
        synchronization.completed_at = now
        synchronization.last_error_code = str(error_code or "").strip()[:100]
        synchronization.last_error_message = _sanitize_error_message(
            error_message
        )

        can_schedule_retry = (
            retry
            and synchronization.is_enabled
            and synchronization.has_attempts_remaining
        )

        if can_schedule_retry:
            synchronization.next_attempt_at = _calculate_retry_time(
                synchronization.attempt_count,
                base_seconds=retry_base_seconds,
                maximum_seconds=retry_max_seconds,
            )
        else:
            synchronization.next_attempt_at = None

        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="FAILED",
            outcome="FAILURE",
            severity="ERROR",
            attempt_number=synchronization.attempt_count,
            correlation_id=correlation_id,
            provider_event_reference=provider_event_reference,
            message=synchronization.last_error_message,
            metadata={
                "error_code": synchronization.last_error_code,
                "retry_scheduled": can_schedule_retry,
                "next_attempt_at": (
                    synchronization.next_attempt_at.isoformat()
                    if synchronization.next_attempt_at
                    else None
                ),
            },
            occurred_at=now,
        )

        return synchronization


def mark_payment_method_synchronization_partially_succeeded(
    synchronization_id,
    *,
    message="",
    provider_metadata=None,
    synchronization_metadata=None,
    correlation_id=None,
):
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        _validate_transition(
            synchronization,
            {PaymentMethodSynchronization.Status.IN_PROGRESS},
            "mark partially successful",
        )

        if provider_metadata is not None:
            synchronization.provider_metadata = _normalize_metadata(
                provider_metadata,
                "provider_metadata",
            )

        if synchronization_metadata is not None:
            synchronization.synchronization_metadata = _normalize_metadata(
                synchronization_metadata,
                "synchronization_metadata",
            )

        synchronization.status = (
            PaymentMethodSynchronization.Status.PARTIALLY_SUCCEEDED
        )
        synchronization.completed_at = now
        synchronization.next_attempt_at = None
        synchronization.last_error_message = _sanitize_error_message(
            message
        )
        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="PARTIALLY_SUCCEEDED",
            outcome="PARTIAL",
            severity="WARNING",
            attempt_number=synchronization.attempt_count,
            correlation_id=correlation_id,
            message=synchronization.last_error_message,
            occurred_at=now,
        )

        return synchronization


def cancel_payment_method_synchronization(
    synchronization_id,
    *,
    reason="",
    correlation_id=None,
):
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        if synchronization.status in {
            PaymentMethodSynchronization.Status.SUCCEEDED,
            PaymentMethodSynchronization.Status.CANCELLED,
            PaymentMethodSynchronization.Status.DISABLED,
        }:
            raise ValidationError(
                "This synchronization cannot be cancelled from its current status."
            )

        if synchronization.status == PaymentMethodSynchronization.Status.IN_PROGRESS:
            synchronization.completed_at = now
        elif synchronization.started_at is None:
            synchronization.started_at = (
                synchronization.last_attempted_at or now
            )
            synchronization.completed_at = now

        synchronization.status = (
            PaymentMethodSynchronization.Status.CANCELLED
        )
        synchronization.next_attempt_at = None
        if reason:
            synchronization.last_error_message = _sanitize_error_message(
                reason
            )
        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="CANCELLED",
            outcome="CANCELLED",
            severity="WARNING",
            attempt_number=synchronization.attempt_count or None,
            correlation_id=correlation_id,
            message=reason or "Payment method synchronization cancelled.",
            occurred_at=now,
        )

        return synchronization


def disable_payment_method_synchronization(
    synchronization_id,
    *,
    reason="",
    correlation_id=None,
):
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        if synchronization.status == PaymentMethodSynchronization.Status.IN_PROGRESS:
            raise ValidationError(
                "An in-progress synchronization must finish or be cancelled before it can be disabled."
            )

        if synchronization.status == PaymentMethodSynchronization.Status.SUCCEEDED:
            raise ValidationError(
                "A successfully completed synchronization cannot be disabled."
            )

        synchronization.is_enabled = False
        synchronization.status = PaymentMethodSynchronization.Status.DISABLED
        synchronization.next_attempt_at = None
        if reason:
            synchronization.last_error_message = _sanitize_error_message(
                reason
            )
        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="DISABLED",
            outcome="DISABLED",
            severity="WARNING",
            correlation_id=correlation_id,
            message=reason or "Payment method synchronization disabled.",
            occurred_at=now,
        )

        return synchronization


def enable_payment_method_synchronization(
    synchronization_id,
    *,
    correlation_id=None,
):
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        if synchronization.is_running:
            raise ValidationError(
                "An in-progress synchronization is already enabled."
            )

        if synchronization.status == PaymentMethodSynchronization.Status.SUCCEEDED:
            raise ValidationError(
                "A successfully completed synchronization does not need to be enabled."
            )

        if synchronization.attempt_count >= synchronization.maximum_attempts:
            raise ValidationError(
                "The maximum number of attempts has been reached. Increase the limit before enabling retries."
            )

        synchronization.is_enabled = True
        synchronization.status = PaymentMethodSynchronization.Status.PENDING
        synchronization.next_attempt_at = None
        synchronization.completed_at = None
        synchronization.started_at = None
        synchronization.last_error_code = ""
        synchronization.last_error_message = ""
        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="ENABLED",
            outcome="SUCCESS",
            severity="INFO",
            correlation_id=correlation_id,
            message="Payment method synchronization enabled.",
            occurred_at=now,
        )

        return synchronization


def schedule_payment_method_synchronization_retry(
    synchronization_id,
    *,
    next_attempt_at=None,
    delay_seconds=None,
    correlation_id=None,
):
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        if not synchronization.can_retry:
            raise ValidationError(
                "This synchronization is not eligible for another attempt."
            )

        if synchronization.status == PaymentMethodSynchronization.Status.IN_PROGRESS:
            raise ValidationError(
                "A retry cannot be scheduled while synchronization is in progress."
            )

        if next_attempt_at is not None and delay_seconds is not None:
            raise ValidationError(
                "Specify either next_attempt_at or delay_seconds, not both."
            )

        if next_attempt_at is None:
            if delay_seconds is not None:
                next_attempt_at = now + timedelta(
                    seconds=max(0, int(delay_seconds))
                )
            else:
                next_attempt_at = now

        if synchronization.completed_at is not None:
            if next_attempt_at < synchronization.completed_at:
                raise ValidationError(
                    {
                        "next_attempt_at": (
                            "The next attempt cannot precede the previous completion."
                        )
                    }
                )

        synchronization.next_attempt_at = next_attempt_at
        synchronization.status = PaymentMethodSynchronization.Status.FAILED
        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="RETRY_SCHEDULED",
            outcome="SCHEDULED",
            severity="INFO",
            attempt_number=synchronization.attempt_count,
            correlation_id=correlation_id,
            message="A synchronization retry was scheduled.",
            metadata={
                "next_attempt_at": next_attempt_at.isoformat(),
            },
            occurred_at=now,
        )

        return synchronization


def reset_payment_method_synchronization_attempts(
    synchronization_id,
    *,
    maximum_attempts=None,
    clear_errors=True,
    correlation_id=None,
):
    now = timezone.now()

    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        if synchronization.is_running:
            raise ValidationError(
                "Attempts cannot be reset while synchronization is in progress."
            )

        if maximum_attempts is not None:
            synchronization.maximum_attempts = maximum_attempts

        synchronization.attempt_count = 0
        synchronization.last_attempted_at = None
        synchronization.last_succeeded_at = None
        synchronization.started_at = None
        synchronization.completed_at = None
        synchronization.next_attempt_at = None

        if clear_errors:
            synchronization.last_error_code = ""
            synchronization.last_error_message = ""

        if synchronization.is_enabled:
            synchronization.status = PaymentMethodSynchronization.Status.PENDING
        else:
            synchronization.status = PaymentMethodSynchronization.Status.DISABLED

        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="ATTEMPTS_RESET",
            outcome="SUCCESS",
            severity="WARNING",
            correlation_id=correlation_id,
            message="Synchronization attempt counters and lifecycle timestamps reset.",
            occurred_at=now,
        )

        return synchronization


def update_payment_method_synchronization_provider_reference(
    synchronization_id,
    *,
    provider_reference,
    provider_resource_reference=None,
    correlation_id=None,
):
    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return None

        if synchronization.is_running:
            raise ValidationError(
                "The provider reference cannot be changed during synchronization."
            )

        if (
            provider_reference is not None
            and provider_reference.provider_id != synchronization.provider_id
        ):
            raise ValidationError(
                {
                    "provider_reference": (
                        "The provider reference must belong to the selected provider."
                    )
                }
            )

        synchronization.provider_reference = provider_reference

        if provider_resource_reference is not None:
            synchronization.provider_resource_reference = (
                provider_resource_reference
            )

        synchronization.save()

        _record_synchronization_log(
            synchronization,
            event_type="PROVIDER_REFERENCE_UPDATED",
            outcome="SUCCESS",
            severity="INFO",
            correlation_id=correlation_id,
            message="Synchronization provider reference updated.",
        )

        return synchronization


def record_payment_method_synchronization_event(
    synchronization_id,
    *,
    event_type,
    outcome=None,
    severity=None,
    message="",
    attempt_number=None,
    correlation_id=None,
    provider_event_reference=None,
    metadata=None,
):
    """
    Record an external event or observation without changing lifecycle state.
    """
    synchronization = get_payment_method_synchronization_by_id(
        synchronization_id
    )
    if synchronization is None:
        return None

    return _record_synchronization_log(
        synchronization,
        event_type=event_type,
        outcome=outcome,
        severity=severity,
        attempt_number=attempt_number,
        correlation_id=correlation_id,
        provider_event_reference=provider_event_reference,
        message=_sanitize_error_message(message),
        metadata=_normalize_metadata(metadata, "metadata"),
    )


def delete_payment_method_synchronization(synchronization_id):
    """
    Delete a synchronization relationship.

    Running synchronizations are protected from deletion to avoid removing
    state while a worker may still be processing it.
    """
    with transaction.atomic():
        synchronization = _get_locked_synchronization(
            synchronization_id
        )
        if synchronization is None:
            return False

        if synchronization.is_running:
            raise ValidationError(
                "An in-progress synchronization cannot be deleted."
            )

        synchronization.delete()
        return True