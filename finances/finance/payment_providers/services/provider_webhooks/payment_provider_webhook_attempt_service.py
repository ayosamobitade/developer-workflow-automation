from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_attempt import (
    PaymentProviderWebhookAttempt,
)
from core.finance.payment_providers.selectors.provider_webhooks import (
    payment_provider_webhook_attempt_selector as attempt_selector,
)


class PaymentProviderWebhookAttemptService:
    """
    Manage the lifecycle of payment provider webhook delivery attempts.

    The service centralizes attempt creation, execution state transitions,
    response recording, failure handling, retry scheduling, and attempt
    retrieval. Mutating operations use database transactions and row locking
    to protect attempt sequence numbers and lifecycle transitions.
    """

    TERMINAL_STATUSES = {
        PaymentProviderWebhookAttempt.Status.SUCCEEDED,
        PaymentProviderWebhookAttempt.Status.FAILED,
        PaymentProviderWebhookAttempt.Status.TIMED_OUT,
        PaymentProviderWebhookAttempt.Status.ABORTED,
    }

    RETRYABLE_FAILURE_STATUSES = {
        PaymentProviderWebhookAttempt.Status.FAILED,
        PaymentProviderWebhookAttempt.Status.TIMED_OUT,
    }

    @staticmethod
    def _get_locked_attempt(attempt_id):
        """
        Retrieve and lock an attempt for a lifecycle mutation.

        Raises:
            PaymentProviderWebhookAttempt.DoesNotExist:
                If the attempt does not exist.
        """
        return (
            PaymentProviderWebhookAttempt.objects.select_for_update()
            .select_related("delivery")
            .get(pk=attempt_id)
        )

    @staticmethod
    def _validate_status(attempt, allowed_statuses, operation):
        """Ensure an attempt is in a valid state for an operation."""
        if attempt.status not in allowed_statuses:
            raise ValidationError(
                {
                    "status": (
                        f"Cannot {operation} an attempt with status "
                        f"'{attempt.status}'."
                    )
                }
            )

    @staticmethod
    def _calculate_duration(attempt, completed_at):
        """Calculate elapsed execution time in milliseconds."""
        if attempt.duration_ms is not None:
            return attempt.duration_ms

        if attempt.started_at is None:
            return None

        elapsed = (completed_at - attempt.started_at).total_seconds()
        return max(int(elapsed * 1000), 0)

    @staticmethod
    def _complete_attempt(attempt, *, status, completed_at=None):
        """Set terminal execution fields consistently."""
        completed_at = completed_at or timezone.now()

        if attempt.started_at and completed_at < attempt.started_at:
            raise ValidationError(
                {
                    "completed_at": (
                        "Completion time cannot be earlier than the "
                        "start time."
                    )
                }
            )

        attempt.status = status
        attempt.completed_at = completed_at
        attempt.duration_ms = (
            PaymentProviderWebhookAttemptService._calculate_duration(
                attempt,
                completed_at,
            )
        )

    @staticmethod
    def _save_attempt(attempt, *, update_fields=None):
        """
        Validate and persist an attempt.

        The model's save method performs full_clean(), so all model-level
        validation rules remain enforced.
        """
        if update_fields is None:
            attempt.save()
        else:
            attempt.save(update_fields=update_fields)

        return attempt

    @classmethod
    @transaction.atomic
    def create_attempt(
        cls,
        *,
        delivery,
        request_url="",
        http_method="POST",
        request_headers=None,
        request_body="",
        request_body_hash="",
        timeout_seconds=30,
        metadata=None,
        started_at=None,
    ):
        """
        Create the next sequential attempt for a webhook delivery.

        The delivery row is locked before determining the next attempt number,
        preventing concurrent workers from allocating the same sequence
        number.

        Args:
            delivery:
                PaymentProviderWebhookDelivery instance.
            request_url:
                Destination URL used for the HTTP request.
            http_method:
                HTTP method used for the request.
            request_headers:
                Redacted request headers.
            request_body:
                Serialized request payload.
            request_body_hash:
                Hash of the serialized request payload.
            timeout_seconds:
                Maximum execution duration in seconds.
            metadata:
                Additional attempt metadata.
            started_at:
                Optional execution start timestamp. Defaults to the model's
                timezone.now default.

        Returns:
            PaymentProviderWebhookAttempt: The newly created attempt.

        Raises:
            ValidationError: If the supplied data is invalid.
            ValueError: If delivery is not a persisted delivery instance.
        """
        if delivery is None or delivery.pk is None:
            raise ValueError(
                "A persisted webhook delivery is required."
            )

        locked_delivery = (
            delivery.__class__.objects.select_for_update().get(
                pk=delivery.pk
            )
        )

        latest_attempt = (
            PaymentProviderWebhookAttempt.objects.filter(
                delivery=locked_delivery
            )
            .order_by("-attempt_number")
            .first()
        )

        next_attempt_number = (
            latest_attempt.attempt_number + 1
            if latest_attempt is not None
            else 1
        )

        attempt = PaymentProviderWebhookAttempt(
            delivery=locked_delivery,
            attempt_number=next_attempt_number,
            status=PaymentProviderWebhookAttempt.Status.PENDING,
            request_url=request_url,
            http_method=http_method,
            request_headers=(
                request_headers if request_headers is not None else {}
            ),
            request_body=request_body,
            request_body_hash=request_body_hash,
            timeout_seconds=timeout_seconds,
            metadata=metadata if metadata is not None else {},
            started_at=started_at or timezone.now(),
        )

        try:
            attempt.save()
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "attempt_number": (
                        "An attempt with this sequence number already "
                        "exists for the delivery."
                    )
                }
            ) from exc

        return attempt

    @classmethod
    @transaction.atomic
    def start_attempt(cls, attempt_id, *, started_at=None):
        """
        Transition a pending attempt to processing.

        Returns:
            PaymentProviderWebhookAttempt: The updated attempt.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            {PaymentProviderWebhookAttempt.Status.PENDING},
            "start",
        )

        attempt.status = PaymentProviderWebhookAttempt.Status.PROCESSING
        attempt.started_at = started_at or timezone.now()
        attempt.completed_at = None
        attempt.duration_ms = None

        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def record_success(
        cls,
        attempt_id,
        *,
        response_status_code,
        response_headers=None,
        response_body="",
        response_body_hash="",
        remote_request_id="",
        completed_at=None,
        duration_ms=None,
        metadata=None,
    ):
        """
        Record a successful HTTP execution.

        Only processing attempts can be completed successfully. Successful
        attempts must have a 2xx HTTP response status.

        Returns:
            PaymentProviderWebhookAttempt: The completed attempt.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            {PaymentProviderWebhookAttempt.Status.PROCESSING},
            "complete successfully",
        )

        if response_status_code is None or not 200 <= response_status_code < 300:
            raise ValidationError(
                {
                    "response_status_code": (
                        "A successful attempt must have a 2xx response "
                        "status."
                    )
                }
            )

        completed_at = completed_at or timezone.now()

        attempt.response_status_code = response_status_code
        attempt.response_headers = (
            response_headers if response_headers is not None else {}
        )
        attempt.response_body = response_body
        attempt.response_body_hash = response_body_hash
        attempt.remote_request_id = remote_request_id
        attempt.error_code = ""
        attempt.error_message = ""
        attempt.error_details = {}
        attempt.is_retryable = False
        attempt.retry_scheduled_at = None

        if metadata is not None:
            attempt.metadata = metadata

        cls._complete_attempt(
            attempt,
            status=PaymentProviderWebhookAttempt.Status.SUCCEEDED,
            completed_at=completed_at,
        )

        if duration_ms is not None:
            if duration_ms < 0:
                raise ValidationError(
                    {
                        "duration_ms": (
                            "Duration must be greater than or equal to zero."
                        )
                    }
                )
            attempt.duration_ms = duration_ms

        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def record_failure(
        cls,
        attempt_id,
        *,
        error_code="",
        error_message="",
        error_details=None,
        response_status_code=None,
        response_headers=None,
        response_body="",
        response_body_hash="",
        remote_request_id="",
        is_retryable=False,
        retry_scheduled_at=None,
        completed_at=None,
        duration_ms=None,
        metadata=None,
    ):
        """
        Record an unsuccessful HTTP execution.

        A retry timestamp is accepted only when the attempt is retryable.
        The model validates that the attempt has a valid failure status,
        completion timestamp, and retry configuration.

        Returns:
            PaymentProviderWebhookAttempt: The failed attempt.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            {PaymentProviderWebhookAttempt.Status.PROCESSING},
            "fail",
        )

        if retry_scheduled_at is not None and not is_retryable:
            raise ValidationError(
                {
                    "is_retryable": (
                        "An attempt with a scheduled retry must be "
                        "marked retryable."
                    )
                }
            )

        attempt.error_code = error_code
        attempt.error_message = error_message
        attempt.error_details = (
            error_details if error_details is not None else {}
        )
        attempt.response_status_code = response_status_code
        attempt.response_headers = (
            response_headers if response_headers is not None else {}
        )
        attempt.response_body = response_body
        attempt.response_body_hash = response_body_hash
        attempt.remote_request_id = remote_request_id
        attempt.is_retryable = is_retryable
        attempt.retry_scheduled_at = retry_scheduled_at

        if metadata is not None:
            attempt.metadata = metadata

        cls._complete_attempt(
            attempt,
            status=PaymentProviderWebhookAttempt.Status.FAILED,
            completed_at=completed_at,
        )

        if duration_ms is not None:
            if duration_ms < 0:
                raise ValidationError(
                    {
                        "duration_ms": (
                            "Duration must be greater than or equal to zero."
                        )
                    }
                )
            attempt.duration_ms = duration_ms

        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def record_timeout(
        cls,
        attempt_id,
        *,
        error_code="TIMEOUT",
        error_message="The webhook request timed out.",
        error_details=None,
        is_retryable=True,
        retry_scheduled_at=None,
        completed_at=None,
        duration_ms=None,
        metadata=None,
    ):
        """
        Mark a processing attempt as timed out.

        A timed-out attempt can be scheduled for retry when marked retryable.

        Returns:
            PaymentProviderWebhookAttempt: The timed-out attempt.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            {PaymentProviderWebhookAttempt.Status.PROCESSING},
            "time out",
        )

        if retry_scheduled_at is not None and not is_retryable:
            raise ValidationError(
                {
                    "is_retryable": (
                        "An attempt with a scheduled retry must be "
                        "marked retryable."
                    )
                }
            )

        attempt.error_code = error_code
        attempt.error_message = error_message
        attempt.error_details = (
            error_details if error_details is not None else {}
        )
        attempt.is_retryable = is_retryable
        attempt.retry_scheduled_at = retry_scheduled_at

        if metadata is not None:
            attempt.metadata = metadata

        cls._complete_attempt(
            attempt,
            status=PaymentProviderWebhookAttempt.Status.TIMED_OUT,
            completed_at=completed_at,
        )

        if duration_ms is not None:
            if duration_ms < 0:
                raise ValidationError(
                    {
                        "duration_ms": (
                            "Duration must be greater than or equal to zero."
                        )
                    }
                )
            attempt.duration_ms = duration_ms

        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def abort_attempt(
        cls,
        attempt_id,
        *,
        error_code="ABORTED",
        error_message="The webhook attempt was aborted.",
        error_details=None,
        completed_at=None,
        duration_ms=None,
        metadata=None,
    ):
        """
        Abort a pending or processing attempt.

        Aborted attempts are terminal and cannot be retried through this
        attempt record.

        Returns:
            PaymentProviderWebhookAttempt: The aborted attempt.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            {
                PaymentProviderWebhookAttempt.Status.PENDING,
                PaymentProviderWebhookAttempt.Status.PROCESSING,
            },
            "abort",
        )

        attempt.error_code = error_code
        attempt.error_message = error_message
        attempt.error_details = (
            error_details if error_details is not None else {}
        )
        attempt.is_retryable = False
        attempt.retry_scheduled_at = None

        if metadata is not None:
            attempt.metadata = metadata

        cls._complete_attempt(
            attempt,
            status=PaymentProviderWebhookAttempt.Status.ABORTED,
            completed_at=completed_at,
        )

        if duration_ms is not None:
            if duration_ms < 0:
                raise ValidationError(
                    {
                        "duration_ms": (
                            "Duration must be greater than or equal to zero."
                        )
                    }
                )
            attempt.duration_ms = duration_ms

        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def schedule_retry(
        cls,
        attempt_id,
        *,
        retry_at,
    ):
        """
        Schedule a retry for an eligible failed or timed-out attempt.

        This operation updates the existing attempt's retry timestamp. It
        does not create another attempt; create_attempt() allocates the next
        attempt when the delivery processor begins the subsequent execution.

        Returns:
            PaymentProviderWebhookAttempt: The updated attempt.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            cls.RETRYABLE_FAILURE_STATUSES,
            "schedule a retry for",
        )

        if not attempt.is_retryable:
            raise ValidationError(
                {
                    "is_retryable": (
                        "Only attempts marked as retryable can be scheduled."
                    )
                }
            )

        if retry_at is None:
            raise ValidationError(
                {"retry_scheduled_at": "A retry timestamp is required."}
            )

        if retry_at < timezone.now():
            raise ValidationError(
                {
                    "retry_scheduled_at": (
                        "The retry timestamp cannot be in the past."
                    )
                }
            )

        attempt.retry_scheduled_at = retry_at
        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def clear_retry_schedule(cls, attempt_id):
        """
        Clear a previously scheduled retry from an eligible attempt.

        Returns:
            PaymentProviderWebhookAttempt: The updated attempt.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            cls.RETRYABLE_FAILURE_STATUSES,
            "clear the retry schedule for",
        )

        if not attempt.is_retryable:
            raise ValidationError(
                {
                    "is_retryable": (
                        "Only retryable attempts can have their retry "
                        "schedule cleared."
                    )
                }
            )

        attempt.retry_scheduled_at = None
        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def update_request_details(
        cls,
        attempt_id,
        *,
        request_url=None,
        http_method=None,
        request_headers=None,
        request_body=None,
        request_body_hash=None,
        timeout_seconds=None,
    ):
        """
        Update request details before or during execution.

        Request details cannot be changed after an attempt reaches a terminal
        status.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            {
                PaymentProviderWebhookAttempt.Status.PENDING,
                PaymentProviderWebhookAttempt.Status.PROCESSING,
            },
            "update request details for",
        )

        if request_url is not None:
            attempt.request_url = request_url

        if http_method is not None:
            attempt.http_method = http_method

        if request_headers is not None:
            attempt.request_headers = request_headers

        if request_body is not None:
            attempt.request_body = request_body

        if request_body_hash is not None:
            attempt.request_body_hash = request_body_hash

        if timeout_seconds is not None:
            attempt.timeout_seconds = timeout_seconds

        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def update_metadata(cls, attempt_id, *, metadata):
        """Replace the metadata object associated with an attempt."""
        attempt = cls._get_locked_attempt(attempt_id)

        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )

        attempt.metadata = metadata
        return cls._save_attempt(attempt)

    @classmethod
    @transaction.atomic
    def mark_non_retryable(cls, attempt_id):
        """
        Disable retry eligibility for a failed or timed-out attempt.

        Any existing retry schedule is cleared.
        """
        attempt = cls._get_locked_attempt(attempt_id)

        cls._validate_status(
            attempt,
            cls.RETRYABLE_FAILURE_STATUSES,
            "change retry eligibility for",
        )

        attempt.is_retryable = False
        attempt.retry_scheduled_at = None

        return cls._save_attempt(attempt)

    @classmethod
    def get_attempt(cls, attempt_id, *, optimize=True):
        """Retrieve an attempt by its primary key."""
        return attempt_selector.get_attempt_by_id(
            attempt_id,
            optimize=optimize,
        )

    @classmethod
    def get_attempts(
        cls,
        *,
        delivery_id=None,
        status=None,
        attempt_number=None,
        is_retryable=None,
        response_status_code=None,
        error_code=None,
        remote_request_id=None,
        http_method=None,
        started_after=None,
        started_before=None,
        completed_after=None,
        completed_before=None,
        retry_scheduled_after=None,
        retry_scheduled_before=None,
        created_after=None,
        created_before=None,
        optimize=True,
    ):
        """Retrieve attempts using the supported selector filters."""
        return attempt_selector.get_attempts(
            delivery_id=delivery_id,
            status=status,
            attempt_number=attempt_number,
            is_retryable=is_retryable,
            response_status_code=response_status_code,
            error_code=error_code,
            remote_request_id=remote_request_id,
            http_method=http_method,
            started_after=started_after,
            started_before=started_before,
            completed_after=completed_after,
            completed_before=completed_before,
            retry_scheduled_after=retry_scheduled_after,
            retry_scheduled_before=retry_scheduled_before,
            created_after=created_after,
            created_before=created_before,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_for_delivery(
        cls,
        delivery_id,
        *,
        optimize=True,
    ):
        """Retrieve attempts for a delivery in attempt-number order."""
        return attempt_selector.get_attempts_for_delivery(
            delivery_id,
            optimize=optimize,
        )

    @classmethod
    def get_attempt_by_number(
        cls,
        delivery_id,
        attempt_number,
        *,
        optimize=True,
    ):
        """Retrieve a specific attempt number for a delivery."""
        return attempt_selector.get_attempt_by_number(
            delivery_id,
            attempt_number,
            optimize=optimize,
        )

    @classmethod
    def get_latest_attempt(cls, delivery_id, *, optimize=True):
        """Retrieve the most recent numbered attempt for a delivery."""
        return attempt_selector.get_latest_attempt_for_delivery(
            delivery_id,
            optimize=optimize,
        )

    @classmethod
    def get_first_attempt(cls, delivery_id, *, optimize=True):
        """Retrieve the first attempt for a delivery."""
        return attempt_selector.get_first_attempt_for_delivery(
            delivery_id,
            optimize=optimize,
        )

    @classmethod
    def get_pending_attempts(cls, *, optimize=True):
        """Retrieve pending attempts."""
        return attempt_selector.get_pending_attempts(
            optimize=optimize
        )

    @classmethod
    def get_processing_attempts(cls, *, optimize=True):
        """Retrieve processing attempts."""
        return attempt_selector.get_processing_attempts(
            optimize=optimize
        )

    @classmethod
    def get_succeeded_attempts(cls, *, optimize=True):
        """Retrieve successful attempts."""
        return attempt_selector.get_succeeded_attempts(
            optimize=optimize
        )

    @classmethod
    def get_failed_attempts(cls, *, optimize=True):
        """Retrieve failed attempts."""
        return attempt_selector.get_failed_attempts(
            optimize=optimize
        )

    @classmethod
    def get_timed_out_attempts(cls, *, optimize=True):
        """Retrieve timed-out attempts."""
        return attempt_selector.get_timed_out_attempts(
            optimize=optimize
        )

    @classmethod
    def get_aborted_attempts(cls, *, optimize=True):
        """Retrieve aborted attempts."""
        return attempt_selector.get_aborted_attempts(
            optimize=optimize
        )

    @classmethod
    def get_terminal_attempts(cls, *, optimize=True):
        """Retrieve all attempts with terminal statuses."""
        return attempt_selector.get_terminal_attempts(
            optimize=optimize
        )

    @classmethod
    def get_retryable_attempts(cls, *, optimize=True):
        """Retrieve failed or timed-out attempts with scheduled retries."""
        return attempt_selector.get_retryable_attempts(
            optimize=optimize
        )

    @classmethod
    def get_due_retry_attempts(
        cls,
        *,
        at=None,
        delivery_id=None,
        optimize=True,
    ):
        """Retrieve retryable attempts whose scheduled time has arrived."""
        return attempt_selector.get_due_retry_attempts(
            at=at,
            delivery_id=delivery_id,
            optimize=optimize,
        )

    @classmethod
    def get_scheduled_retry_attempts(
        cls,
        *,
        delivery_id=None,
        optimize=True,
    ):
        """Retrieve all attempts with a scheduled retry."""
        return attempt_selector.get_scheduled_retry_attempts(
            delivery_id=delivery_id,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_with_errors(cls, *, optimize=True):
        """Retrieve attempts containing error information."""
        return attempt_selector.get_attempts_with_errors(
            optimize=optimize
        )

    @classmethod
    def get_attempts_with_response(
        cls,
        *,
        status_code=None,
        optimize=True,
    ):
        """Retrieve attempts that recorded an HTTP response."""
        return attempt_selector.get_attempts_with_response(
            status_code=status_code,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_by_response_status_range(
        cls,
        minimum_status_code,
        maximum_status_code,
        *,
        optimize=True,
    ):
        """Retrieve attempts with response codes in an inclusive range."""
        return attempt_selector.get_attempts_by_response_status_range(
            minimum_status_code,
            maximum_status_code,
            optimize=optimize,
        )

    @classmethod
    def get_successful_http_attempts(cls, *, optimize=True):
        """Retrieve attempts with 2xx HTTP responses."""
        return attempt_selector.get_successful_http_attempts(
            optimize=optimize
        )

    @classmethod
    def get_client_error_attempts(cls, *, optimize=True):
        """Retrieve attempts with 4xx HTTP responses."""
        return attempt_selector.get_client_error_attempts(
            optimize=optimize
        )

    @classmethod
    def get_server_error_attempts(cls, *, optimize=True):
        """Retrieve attempts with 5xx HTTP responses."""
        return attempt_selector.get_server_error_attempts(
            optimize=optimize
        )

    @classmethod
    def get_attempts_by_error_code(
        cls,
        error_code,
        *,
        optimize=True,
    ):
        """Retrieve attempts matching an exact error code."""
        return attempt_selector.get_attempts_by_error_code(
            error_code,
            optimize=optimize,
        )

    @classmethod
    def get_attempt_by_remote_request_id(
        cls,
        remote_request_id,
        *,
        optimize=True,
    ):
        """Retrieve the first attempt matching a provider request ID."""
        return attempt_selector.get_attempt_by_remote_request_id(
            remote_request_id,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_for_remote_request(
        cls,
        remote_request_id,
        *,
        optimize=True,
    ):
        """Retrieve all attempts matching a provider request ID."""
        return attempt_selector.get_attempts_for_remote_request(
            remote_request_id,
            optimize=optimize,
        )

    @classmethod
    def get_long_running_attempts(
        cls,
        *,
        minimum_duration_ms,
        at=None,
        optimize=True,
    ):
        """Retrieve attempts whose execution duration meets a threshold."""
        return attempt_selector.get_long_running_attempts(
            minimum_duration_ms=minimum_duration_ms,
            at=at,
            optimize=optimize,
        )

    @classmethod
    def search_attempts(cls, search_term, *, optimize=True):
        """Search attempts by request, response, and error identifiers."""
        return attempt_selector.search_attempts(
            search_term,
            optimize=optimize,
        )

    @classmethod
    def get_recent_attempts(
        cls,
        *,
        limit=100,
        delivery_id=None,
        status=None,
        optimize=True,
    ):
        """Retrieve the most recently created attempts."""
        return attempt_selector.get_recent_attempts(
            limit=limit,
            delivery_id=delivery_id,
            status=status,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_started_between(
        cls,
        start,
        end,
        *,
        optimize=True,
    ):
        """Retrieve attempts started within an inclusive date range."""
        return attempt_selector.get_attempts_started_between(
            start,
            end,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_completed_between(
        cls,
        start,
        end,
        *,
        optimize=True,
    ):
        """Retrieve attempts completed within an inclusive date range."""
        return attempt_selector.get_attempts_completed_between(
            start,
            end,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_within_delivery_status(
        cls,
        delivery_status,
        *,
        optimize=True,
    ):
        """Retrieve attempts whose parent delivery has the given status."""
        return attempt_selector.get_attempts_within_delivery_status(
            delivery_status,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_for_endpoint(
        cls,
        endpoint_id,
        *,
        optimize=True,
    ):
        """Retrieve attempts associated with a webhook endpoint."""
        return attempt_selector.get_attempts_for_endpoint(
            endpoint_id,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_for_event(
        cls,
        event_id,
        *,
        optimize=True,
    ):
        """Retrieve attempts associated with a webhook event."""
        return attempt_selector.get_attempts_for_event(
            event_id,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_for_active_deliveries(cls, *, optimize=True):
        """Retrieve attempts belonging to active webhook deliveries."""
        return attempt_selector.get_attempts_for_active_deliveries(
            optimize=optimize
        )

    @classmethod
    def get_attempts_with_delivery(
        cls,
        *,
        delivery_id=None,
        status=None,
        optimize=True,
    ):
        """Retrieve attempts with their parent delivery and related records."""
        return attempt_selector.get_attempts_with_delivery(
            delivery_id=delivery_id,
            status=status,
            optimize=optimize,
        )

    @classmethod
    def get_delivery_attempt_summary(
        cls,
        delivery_id,
        *,
        optimize=True,
    ):
        """Retrieve the complete ordered attempt history for a delivery."""
        return attempt_selector.get_delivery_attempt_summary(
            delivery_id,
            optimize=optimize,
        )

    @classmethod
    def get_attempts_with_retry_scheduled_between(
        cls,
        start,
        end,
        *,
        optimize=True,
    ):
        """Retrieve retryable attempts scheduled within a date range."""
        return attempt_selector.get_attempts_with_retry_scheduled_between(
            start,
            end,
            optimize=optimize,
        )