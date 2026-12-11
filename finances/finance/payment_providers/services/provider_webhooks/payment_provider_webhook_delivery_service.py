from datetime import datetime
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_delivery import (
    PaymentProviderWebhookDelivery,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_delivery_selector import (
    get_cancelled_deliveries,
    get_delivered_deliveries,
    get_deliveries,
    get_deliveries_by_status,
    get_deliveries_for_endpoint,
    get_deliveries_for_event,
    get_deliveries_with_attempt_counts,
    get_deliveries_with_attempts,
    get_deliveries_with_errors,
    get_delivery_by_id,
    get_delivery_by_reference,
    get_delivery_queryset,
    get_delivery_with_attempts,
    get_due_deliveries,
    get_exhausted_deliveries,
    get_failed_deliveries,
    get_overdue_deliveries,
    get_pending_deliveries,
    get_processing_deliveries,
    get_recent_deliveries,
    get_retryable_deliveries,
    get_retrying_deliveries,
    get_terminal_deliveries,
    search_deliveries,
)


class PaymentProviderWebhookDeliveryService:
    """
    Manage the lifecycle of payment-provider webhook deliveries.

    This service coordinates logical delivery state. Individual network
    executions and their request/response details remain the responsibility
    of PaymentProviderWebhookAttempt and its service.

    State-changing operations lock the delivery row to prevent concurrent
    workers from claiming or completing the same logical delivery.
    """

    MODEL = PaymentProviderWebhookDelivery

    RETRYABLE_STATUSES = {
        MODEL.Status.PENDING,
        MODEL.Status.FAILED,
        MODEL.Status.RETRYING,
    }

    TERMINAL_STATUSES = {
        MODEL.Status.DELIVERED,
        MODEL.Status.CANCELLED,
        MODEL.Status.EXHAUSTED,
    }

    @classmethod
    def _now(cls):
        return timezone.now()

    @classmethod
    def _get_locked_delivery(cls, delivery_id):
        """
        Retrieve and lock a delivery row.

        Raises:
            PaymentProviderWebhookDelivery.DoesNotExist: If no delivery
                matches the supplied primary key.
        """
        return (
            cls.MODEL.objects.select_for_update()
            .filter(pk=delivery_id)
            .first()
        )

    @classmethod
    def _require_delivery(cls, delivery_id):
        delivery = cls._get_locked_delivery(delivery_id)

        if delivery is None:
            raise cls.MODEL.DoesNotExist(
                f"Webhook delivery '{delivery_id}' does not exist."
            )

        return delivery

    @classmethod
    def _validate_response_status_code(cls, status_code):
        if status_code is None:
            return

        if (
            not isinstance(status_code, int)
            or isinstance(status_code, bool)
            or not 100 <= status_code <= 599
        ):
            raise ValidationError(
                {
                    "response_status_code": (
                        "Response status code must be an integer between "
                        "100 and 599."
                    )
                }
            )

    @classmethod
    def _validate_json_object(cls, value, field_name):
        if value is not None and not isinstance(value, dict):
            raise ValidationError(
                {field_name: f"{field_name.replace('_', ' ').capitalize()} must be a JSON object."}
            )

    @classmethod
    def _save_delivery(cls, delivery, *, update_fields=None):
        """
        Save a delivery through its model validation.

        The model's save method performs full_clean(), so invalid lifecycle
        combinations are rejected before persistence.
        """
        if update_fields is not None:
            update_fields = set(update_fields)
            update_fields.add("updated_at")

        delivery.save(update_fields=update_fields)
        return delivery

    @classmethod
    @transaction.atomic
    def create_delivery(
        cls,
        *,
        endpoint,
        event,
        delivery_reference,
        payload=None,
        payload_hash="",
        event_type="",
        event_reference="",
        http_method="POST",
        request_headers=None,
        maximum_attempts=5,
        scheduled_at=None,
        metadata=None,
    ):
        """
        Create a pending logical delivery.

        The payload and request headers are stored as snapshots. Sensitive
        authentication credentials should not be included in request_headers.
        """
        cls._validate_json_object(payload, "payload")
        cls._validate_json_object(request_headers, "request_headers")
        cls._validate_json_object(metadata, "metadata")

        if not delivery_reference:
            raise ValidationError(
                {"delivery_reference": "A delivery reference is required."}
            )

        if maximum_attempts < 1:
            raise ValidationError(
                {"maximum_attempts": "Maximum attempts must be at least one."}
            )

        delivery = cls.MODEL(
            endpoint=endpoint,
            event=event,
            delivery_reference=delivery_reference,
            status=cls.MODEL.Status.PENDING,
            payload=payload if payload is not None else {},
            payload_hash=payload_hash,
            event_type=event_type,
            event_reference=event_reference,
            http_method=http_method,
            request_headers=(
                request_headers if request_headers is not None else {}
            ),
            maximum_attempts=maximum_attempts,
            scheduled_at=scheduled_at or cls._now(),
            is_active=True,
            metadata=metadata if metadata is not None else {},
        )

        delivery.save()
        return delivery

    @classmethod
    @transaction.atomic
    def start_delivery(
        cls,
        delivery_id,
        *,
        at=None,
        allow_early_execution=False,
    ):
        """
        Claim a delivery for processing.

        The attempt counter is incremented when execution starts. This makes
        concurrent workers unable to claim the same available attempt.

        Pending deliveries respect scheduled_at. Retrying and failed
        deliveries respect next_attempt_at unless early execution is
        explicitly requested.
        """
        delivery = cls._require_delivery(delivery_id)
        reference_time = at or cls._now()

        if not delivery.is_active:
            raise ValidationError(
                {"is_active": "An inactive delivery cannot be started."}
            )

        if delivery.status not in cls.RETRYABLE_STATUSES:
            raise ValidationError(
                {"status": "This delivery is not in a retryable state."}
            )

        if delivery.attempt_count >= delivery.maximum_attempts:
            raise ValidationError(
                {
                    "attempt_count": (
                        "The delivery has no remaining execution attempts."
                    )
                }
            )

        if not allow_early_execution:
            if (
                delivery.status == cls.MODEL.Status.PENDING
                and delivery.scheduled_at > reference_time
            ):
                raise ValidationError(
                    {"scheduled_at": "The delivery is not due for execution."}
                )

            if delivery.status in {
                cls.MODEL.Status.FAILED,
                cls.MODEL.Status.RETRYING,
            }:
                if (
                    delivery.next_attempt_at is None
                    or delivery.next_attempt_at > reference_time
                ):
                    raise ValidationError(
                        {
                            "next_attempt_at": (
                                "The delivery is not scheduled for execution."
                            )
                        }
                    )

        delivery.status = cls.MODEL.Status.PROCESSING
        delivery.started_at = reference_time
        delivery.attempt_count += 1
        delivery.next_attempt_at = None
        delivery.failed_at = None
        delivery.is_active = True

        return cls._save_delivery(
            delivery,
            update_fields={
                "status",
                "started_at",
                "attempt_count",
                "next_attempt_at",
                "failed_at",
                "is_active",
            },
        )

    @classmethod
    @transaction.atomic
    def mark_delivered(
        cls,
        delivery_id,
        *,
        response_status_code=None,
        response_headers=None,
        response_body="",
        response_received_at=None,
        at=None,
    ):
        """
        Mark a processing delivery as successfully delivered.

        A successful delivery is terminal and cannot be retried.
        """
        cls._validate_response_status_code(response_status_code)
        cls._validate_json_object(response_headers, "response_headers")

        delivery = cls._require_delivery(delivery_id)

        if delivery.status != cls.MODEL.Status.PROCESSING:
            raise ValidationError(
                {"status": "Only a processing delivery can be marked delivered."}
            )

        completed_at = at or cls._now()

        delivery.status = cls.MODEL.Status.DELIVERED
        delivery.delivered_at = completed_at
        delivery.response_status_code = response_status_code
        delivery.response_headers = (
            response_headers if response_headers is not None else {}
        )
        delivery.response_body = response_body or ""
        delivery.response_received_at = response_received_at or completed_at
        delivery.next_attempt_at = None
        delivery.failed_at = None
        delivery.last_error_code = ""
        delivery.last_error_message = ""
        delivery.is_active = False

        return cls._save_delivery(
            delivery,
            update_fields={
                "status",
                "delivered_at",
                "response_status_code",
                "response_headers",
                "response_body",
                "response_received_at",
                "next_attempt_at",
                "failed_at",
                "last_error_code",
                "last_error_message",
                "is_active",
            },
        )

    @classmethod
    @transaction.atomic
    def mark_failed(
        cls,
        delivery_id,
        *,
        error_code="",
        error_message="",
        response_status_code=None,
        response_headers=None,
        response_body="",
        response_received_at=None,
        retry_at=None,
        at=None,
    ):
        """
        Record a failed execution.

        When attempts remain, the delivery becomes FAILED or RETRYING
        depending on whether retry_at was supplied. When the attempt limit
        has been reached, it becomes terminal EXHAUSTED.
        """
        cls._validate_response_status_code(response_status_code)
        cls._validate_json_object(response_headers, "response_headers")

        delivery = cls._require_delivery(delivery_id)

        if delivery.status != cls.MODEL.Status.PROCESSING:
            raise ValidationError(
                {"status": "Only a processing delivery can be marked failed."}
            )

        failed_at = at or cls._now()

        delivery.failed_at = failed_at
        delivery.response_status_code = response_status_code
        delivery.response_headers = (
            response_headers if response_headers is not None else {}
        )
        delivery.response_body = response_body or ""
        delivery.response_received_at = response_received_at or failed_at
        delivery.last_error_code = error_code or ""
        delivery.last_error_message = error_message or ""

        if delivery.attempt_count >= delivery.maximum_attempts:
            delivery.status = cls.MODEL.Status.EXHAUSTED
            delivery.next_attempt_at = None
            delivery.is_active = False
        elif retry_at is not None:
            if retry_at <= failed_at:
                raise ValidationError(
                    {"retry_at": "The retry time must be later than the failure time."}
                )

            delivery.status = cls.MODEL.Status.RETRYING
            delivery.next_attempt_at = retry_at
            delivery.is_active = True
        else:
            delivery.status = cls.MODEL.Status.FAILED
            delivery.next_attempt_at = None
            delivery.is_active = True

        return cls._save_delivery(
            delivery,
            update_fields={
                "status",
                "failed_at",
                "response_status_code",
                "response_headers",
                "response_body",
                "response_received_at",
                "last_error_code",
                "last_error_message",
                "next_attempt_at",
                "is_active",
            },
        )

    @classmethod
    @transaction.atomic
    def schedule_retry(
        cls,
        delivery_id,
        *,
        retry_at,
        error_code=None,
        error_message=None,
    ):
        """
        Schedule a failed, pending, or retrying delivery for another attempt.

        This method does not increment attempt_count. The counter is
        incremented when start_delivery successfully claims the execution.
        """
        if retry_at is None:
            raise ValidationError(
                {"retry_at": "A retry timestamp is required."}
            )

        delivery = cls._require_delivery(delivery_id)

        if not delivery.is_active:
            raise ValidationError(
                {"is_active": "An inactive delivery cannot be rescheduled."}
            )

        if delivery.status not in cls.RETRYABLE_STATUSES:
            raise ValidationError(
                {"status": "This delivery cannot be scheduled for retry."}
            )

        if delivery.attempt_count >= delivery.maximum_attempts:
            raise ValidationError(
                {
                    "attempt_count": (
                        "The delivery has no remaining execution attempts."
                    )
                }
            )

        delivery.status = cls.MODEL.Status.RETRYING
        delivery.next_attempt_at = retry_at

        if error_code is not None:
            delivery.last_error_code = error_code

        if error_message is not None:
            delivery.last_error_message = error_message

        return cls._save_delivery(
            delivery,
            update_fields={
                "status",
                "next_attempt_at",
                "last_error_code",
                "last_error_message",
            },
        )

    @classmethod
    @transaction.atomic
    def cancel_delivery(
        cls,
        delivery_id,
        *,
        at=None,
        reason="",
    ):
        """
        Cancel a delivery that has not reached a terminal state.
        """
        delivery = cls._require_delivery(delivery_id)

        if delivery.is_terminal:
            raise ValidationError(
                {"status": "A terminal delivery cannot be cancelled."}
            )

        cancelled_at = at or cls._now()

        delivery.status = cls.MODEL.Status.CANCELLED
        delivery.cancelled_at = cancelled_at
        delivery.next_attempt_at = None
        delivery.last_error_message = reason or delivery.last_error_message
        delivery.is_active = False

        return cls._save_delivery(
            delivery,
            update_fields={
                "status",
                "cancelled_at",
                "next_attempt_at",
                "last_error_message",
                "is_active",
            },
        )

    @classmethod
    @transaction.atomic
    def exhaust_delivery(
        cls,
        delivery_id,
        *,
        at=None,
        error_code=None,
        error_message=None,
    ):
        """
        Mark a delivery exhausted when its maximum attempt count is reached.
        """
        delivery = cls._require_delivery(delivery_id)

        if delivery.is_terminal:
            raise ValidationError(
                {"status": "A terminal delivery cannot be exhausted again."}
            )

        if delivery.attempt_count < delivery.maximum_attempts:
            raise ValidationError(
                {
                    "attempt_count": (
                        "A delivery can be exhausted only after reaching "
                        "its maximum number of attempts."
                    )
                }
            )

        delivery.status = cls.MODEL.Status.EXHAUSTED
        delivery.next_attempt_at = None
        delivery.failed_at = at or cls._now()
        delivery.is_active = False

        if error_code is not None:
            delivery.last_error_code = error_code

        if error_message is not None:
            delivery.last_error_message = error_message

        return cls._save_delivery(
            delivery,
            update_fields={
                "status",
                "next_attempt_at",
                "failed_at",
                "is_active",
                "last_error_code",
                "last_error_message",
            },
        )

    @classmethod
    @transaction.atomic
    def update_response(
        cls,
        delivery_id,
        *,
        response_status_code=None,
        response_headers=None,
        response_body=None,
        response_received_at=None,
    ):
        """
        Update the latest response snapshot without changing delivery status.
        """
        cls._validate_response_status_code(response_status_code)
        cls._validate_json_object(response_headers, "response_headers")

        delivery = cls._require_delivery(delivery_id)

        if delivery.is_terminal:
            raise ValidationError(
                {"status": "A terminal delivery response cannot be modified."}
            )

        update_fields = set()

        if response_status_code is not None:
            delivery.response_status_code = response_status_code
            update_fields.add("response_status_code")

        if response_headers is not None:
            delivery.response_headers = response_headers
            update_fields.add("response_headers")

        if response_body is not None:
            delivery.response_body = response_body
            update_fields.add("response_body")

        if response_received_at is not None:
            delivery.response_received_at = response_received_at
            update_fields.add("response_received_at")

        if not update_fields:
            return delivery

        return cls._save_delivery(
            delivery,
            update_fields=update_fields,
        )

    @classmethod
    @transaction.atomic
    def update_delivery_metadata(cls, delivery_id, *, metadata, merge=True):
        """
        Replace or merge delivery metadata.

        Metadata must be a JSON object. Existing metadata is copied before
        modification so callers cannot mutate the in-memory stored value.
        """
        cls._validate_json_object(metadata, "metadata")

        if metadata is None:
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )

        delivery = cls._require_delivery(delivery_id)

        if merge:
            updated_metadata = dict(delivery.metadata or {})
            updated_metadata.update(metadata)
        else:
            updated_metadata = dict(metadata)

        delivery.metadata = updated_metadata

        return cls._save_delivery(
            delivery,
            update_fields={"metadata"},
        )

    @classmethod
    @transaction.atomic
    def update_delivery_schedule(
        cls,
        delivery_id,
        *,
        scheduled_at,
    ):
        """
        Change the scheduled execution time of a pending delivery.
        """
        if scheduled_at is None:
            raise ValidationError(
                {"scheduled_at": "A scheduled timestamp is required."}
            )

        delivery = cls._require_delivery(delivery_id)

        if delivery.status != cls.MODEL.Status.PENDING:
            raise ValidationError(
                {"status": "Only pending deliveries can have their initial schedule changed."}
            )

        delivery.scheduled_at = scheduled_at

        return cls._save_delivery(
            delivery,
            update_fields={"scheduled_at"},
        )

    @classmethod
    @transaction.atomic
    def reactivate_delivery(
        cls,
        delivery_id,
        *,
        scheduled_at=None,
        reset_attempt_count=False,
    ):
        """
        Reactivate a failed or cancelled delivery.

        Reactivation is an explicit administrative operation. Exhausted and
        delivered deliveries cannot be reactivated through this method.
        Attempt history is preserved unless reset_attempt_count is explicitly
        requested.
        """
        delivery = cls._require_delivery(delivery_id)

        if delivery.status in {
            cls.MODEL.Status.DELIVERED,
            cls.MODEL.Status.EXHAUSTED,
        }:
            raise ValidationError(
                {"status": "Delivered or exhausted deliveries cannot be reactivated."}
            )

        if delivery.status not in {
            cls.MODEL.Status.FAILED,
            cls.MODEL.Status.CANCELLED,
        }:
            raise ValidationError(
                {"status": "Only failed or cancelled deliveries can be reactivated."}
            )

        if reset_attempt_count:
            delivery.attempt_count = 0

        if delivery.attempt_count >= delivery.maximum_attempts:
            raise ValidationError(
                {
                    "attempt_count": (
                        "The delivery has no remaining attempts. "
                        "Increase maximum_attempts before reactivation."
                    )
                }
            )

        delivery.status = cls.MODEL.Status.PENDING
        delivery.is_active = True
        delivery.scheduled_at = scheduled_at or cls._now()
        delivery.next_attempt_at = None
        delivery.started_at = None
        delivery.delivered_at = None
        delivery.cancelled_at = None
        delivery.failed_at = None

        return cls._save_delivery(
            delivery,
            update_fields={
                "attempt_count",
                "status",
                "is_active",
                "scheduled_at",
                "next_attempt_at",
                "started_at",
                "delivered_at",
                "cancelled_at",
                "failed_at",
            },
        )

    @classmethod
    @transaction.atomic
    def increase_maximum_attempts(
        cls,
        delivery_id,
        *,
        maximum_attempts,
    ):
        """
        Increase the configured attempt limit for a non-terminal delivery.
        """
        if maximum_attempts < 1:
            raise ValidationError(
                {"maximum_attempts": "Maximum attempts must be at least one."}
            )

        delivery = cls._require_delivery(delivery_id)

        if delivery.is_terminal:
            raise ValidationError(
                {"status": "The attempt limit of a terminal delivery cannot be changed."}
            )

        if maximum_attempts <= delivery.attempt_count:
            raise ValidationError(
                {
                    "maximum_attempts": (
                        "Maximum attempts must be greater than the current "
                        "attempt count."
                    )
                }
            )

        if maximum_attempts < delivery.maximum_attempts:
            raise ValidationError(
                {"maximum_attempts": "This operation only allows increasing the attempt limit."}
            )

        delivery.maximum_attempts = maximum_attempts

        return cls._save_delivery(
            delivery,
            update_fields={"maximum_attempts"},
        )

    @classmethod
    def get_delivery(cls, delivery_id, *, optimize=True):
        return get_delivery_by_id(delivery_id, optimize=optimize)

    @classmethod
    def get_delivery_by_reference(
        cls,
        delivery_reference,
        *,
        optimize=True,
    ):
        return get_delivery_by_reference(
            delivery_reference,
            optimize=optimize,
        )

    @classmethod
    def get_deliveries(cls, **filters):
        return get_deliveries(**filters)

    @classmethod
    def get_deliveries_for_endpoint(
        cls,
        endpoint_id,
        *,
        optimize=True,
    ):
        return get_deliveries_for_endpoint(
            endpoint_id,
            optimize=optimize,
        )

    @classmethod
    def get_deliveries_for_event(
        cls,
        event_id,
        *,
        optimize=True,
    ):
        return get_deliveries_for_event(
            event_id,
            optimize=optimize,
        )

    @classmethod
    def get_deliveries_by_status(
        cls,
        status,
        *,
        optimize=True,
    ):
        return get_deliveries_by_status(
            status,
            optimize=optimize,
        )

    @classmethod
    def get_pending_deliveries(cls, *, optimize=True):
        return get_pending_deliveries(optimize=optimize)

    @classmethod
    def get_processing_deliveries(cls, *, optimize=True):
        return get_processing_deliveries(optimize=optimize)

    @classmethod
    def get_retrying_deliveries(cls, *, optimize=True):
        return get_retrying_deliveries(optimize=optimize)

    @classmethod
    def get_failed_deliveries(cls, *, optimize=True):
        return get_failed_deliveries(optimize=optimize)

    @classmethod
    def get_delivered_deliveries(cls, *, optimize=True):
        return get_delivered_deliveries(optimize=optimize)

    @classmethod
    def get_terminal_deliveries(cls, *, optimize=True):
        return get_terminal_deliveries(optimize=optimize)

    @classmethod
    def get_retryable_deliveries(cls, *, optimize=True):
        return get_retryable_deliveries(optimize=optimize)

    @classmethod
    def get_due_deliveries(
        cls,
        *,
        at=None,
        endpoint_id=None,
        optimize=True,
    ):
        return get_due_deliveries(
            at=at,
            endpoint_id=endpoint_id,
            optimize=optimize,
        )

    @classmethod
    def get_overdue_deliveries(cls, *, at=None, optimize=True):
        return get_overdue_deliveries(
            at=at,
            optimize=optimize,
        )

    @classmethod
    def get_exhausted_deliveries(cls, *, optimize=True):
        return get_exhausted_deliveries(optimize=optimize)

    @classmethod
    def get_cancelled_deliveries(cls, *, optimize=True):
        return get_cancelled_deliveries(optimize=optimize)

    @classmethod
    def get_deliveries_with_attempts(
        cls,
        *,
        endpoint_id=None,
        status=None,
        optimize=True,
    ):
        return get_deliveries_with_attempts(
            endpoint_id=endpoint_id,
            status=status,
            optimize=optimize,
        )

    @classmethod
    def get_delivery_with_attempts(cls, delivery_id):
        return get_delivery_with_attempts(delivery_id)

    @classmethod
    def get_deliveries_with_attempt_counts(cls, *, optimize=True):
        return get_deliveries_with_attempt_counts(optimize=optimize)

    @classmethod
    def search_deliveries(cls, search_term, *, optimize=True):
        return search_deliveries(
            search_term,
            optimize=optimize,
        )

    @classmethod
    def get_deliveries_with_errors(cls, *, optimize=True):
        return get_deliveries_with_errors(optimize=optimize)

    @classmethod
    def get_recent_deliveries(
        cls,
        *,
        limit=100,
        endpoint_id=None,
        optimize=True,
    ):
        return get_recent_deliveries(
            limit=limit,
            endpoint_id=endpoint_id,
            optimize=optimize,
        )

    @classmethod
    def get_delivery_queryset(cls, *, optimize=True):
        return get_delivery_queryset(optimize=optimize)