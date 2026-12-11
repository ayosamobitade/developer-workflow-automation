from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction as db_transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_attempt import (
    PaymentProviderTransactionAttempt,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_attempt_selector import (
    filter_payment_provider_transaction_attempts,
    get_first_payment_provider_transaction_attempt,
    get_latest_payment_provider_transaction_attempt,
    get_next_payment_provider_transaction_attempt_number,
    get_payment_provider_transaction_attempt_by_id,
    get_payment_provider_transaction_attempt_by_idempotency_key,
    get_payment_provider_transaction_attempt_by_provider_reference,
    get_payment_provider_transaction_attempt_by_request_id,
    get_payment_provider_transaction_attempt_by_transaction_and_number,
    get_payment_provider_transaction_attempt_count,
    get_payment_provider_transaction_attempt_queryset,
    get_payment_provider_transaction_attempts_by_correlation_id,
    get_payment_provider_transaction_attempts_by_outcome,
    get_payment_provider_transaction_attempts_by_period,
    get_payment_provider_transaction_attempts_by_provider,
    get_payment_provider_transaction_attempts_by_provider_reference,
    get_payment_provider_transaction_attempts_by_request_id,
    get_payment_provider_transaction_attempts_by_source,
    get_payment_provider_transaction_attempts_by_status,
    get_payment_provider_transaction_attempts_by_transaction,
    get_payment_provider_transaction_attempts_by_type,
    get_payment_provider_transaction_attempts_for_amount_range,
    get_payment_provider_transaction_attempts_for_dashboard,
    get_payment_provider_transaction_attempts_for_metadata_value,
    get_payment_provider_transaction_attempts_for_provider_reconciliation,
    get_payment_provider_transaction_attempts_for_transaction_history,
    get_payment_provider_transaction_attempts_grouped_by_outcome,
    get_payment_provider_transaction_attempts_grouped_by_type,
    get_payment_provider_transaction_attempts_ordered,
    get_payment_provider_transaction_attempts_started_since,
    get_payment_provider_transaction_attempts_completed_since,
    get_payment_provider_transaction_attempts_failed_since,
    get_payment_provider_transaction_attempts_with_duration,
    get_payment_provider_transaction_attempts_without_duration,
    get_payment_provider_transaction_attempts_with_failure_details,
    get_payment_provider_transaction_attempts_with_related_data,
    get_payment_provider_transaction_attempts_with_status,
    get_payment_provider_transaction_attempts_without_status,
    get_long_running_payment_provider_transaction_attempts,
    get_pending_payment_provider_transaction_attempts,
    get_processing_payment_provider_transaction_attempts,
    get_recent_payment_provider_transaction_attempts,
    get_retry_payment_provider_transaction_attempts,
    get_failover_payment_provider_transaction_attempts,
    get_successful_payment_provider_transaction_attempts,
    get_failed_payment_provider_transaction_attempts,
    get_terminal_payment_provider_transaction_attempts,
)


class PaymentProviderTransactionAttemptService:
    """
    Application service for creating, managing, and querying payment
    provider transaction attempts.

    The service keeps attempt-level lifecycle operations atomic, validates
    model invariants through the model's save method, and exposes the
    supplied selector operations through a consistent service interface.
    """

    MODEL = PaymentProviderTransactionAttempt

    TERMINAL_OUTCOMES = {
        PaymentProviderTransactionAttempt.Outcome.SUCCESS,
        PaymentProviderTransactionAttempt.Outcome.FAILURE,
        PaymentProviderTransactionAttempt.Outcome.CANCELLED,
        PaymentProviderTransactionAttempt.Outcome.EXPIRED,
    }

    NON_TERMINAL_OUTCOMES = {
        PaymentProviderTransactionAttempt.Outcome.PENDING,
        PaymentProviderTransactionAttempt.Outcome.PROCESSING,
        PaymentProviderTransactionAttempt.Outcome.UNKNOWN,
    }

    @classmethod
    @db_transaction.atomic
    def create_attempt(
        cls,
        *,
        transaction,
        attempt_number=None,
        attempt_type=PaymentProviderTransactionAttempt.AttemptType.INITIAL,
        outcome=PaymentProviderTransactionAttempt.Outcome.PENDING,
        status=None,
        source=PaymentProviderTransactionAttempt.Source.PLATFORM,
        provider_reference="",
        idempotency_key="",
        request_id="",
        correlation_id="",
        amount=None,
        currency="",
        started_at=None,
        processing_started_at=None,
        completed_at=None,
        failed_at=None,
        cancelled_at=None,
        expired_at=None,
        duration_ms=None,
        failure_code="",
        failure_message="",
        provider_response_code="",
        provider_response_message="",
        request_metadata=None,
        response_metadata=None,
        metadata=None,
    ):
        """
        Create an attempt for a transaction.

        When no attempt number is supplied, the next available sequence
        number is determined while the transaction is locked.
        """
        if transaction is None:
            raise ValidationError(
                {"transaction": "A parent transaction is required."}
            )

        if attempt_number is None:
            attempt_number = cls.get_next_attempt_number(
                transaction,
                lock=True,
            )

        attempt = cls.MODEL(
            transaction=transaction,
            attempt_number=attempt_number,
            attempt_type=attempt_type,
            outcome=outcome,
            status=status,
            source=source,
            provider_reference=provider_reference,
            idempotency_key=idempotency_key,
            request_id=request_id,
            correlation_id=correlation_id,
            amount=amount,
            currency=currency,
            started_at=started_at or timezone.now(),
            processing_started_at=processing_started_at,
            completed_at=completed_at,
            failed_at=failed_at,
            cancelled_at=cancelled_at,
            expired_at=expired_at,
            duration_ms=duration_ms,
            failure_code=failure_code,
            failure_message=failure_message,
            provider_response_code=provider_response_code,
            provider_response_message=provider_response_message,
            request_metadata=(
                {} if request_metadata is None else request_metadata
            ),
            response_metadata=(
                {} if response_metadata is None else response_metadata
            ),
            metadata={} if metadata is None else metadata,
        )

        try:
            attempt.save()
        except IntegrityError as exc:
            raise ValidationError(
                "The attempt conflicts with an existing attempt for this transaction."
            ) from exc

        return attempt

    @classmethod
    @db_transaction.atomic
    def update_attempt(cls, attempt, *, update_fields=None, **attributes):
        """
        Update an attempt after checking that the requested fields are
        editable through this service.
        """
        attempt = cls._resolve_attempt(attempt, lock=True)

        allowed_fields = {
            "attempt_type",
            "outcome",
            "status",
            "source",
            "provider_reference",
            "idempotency_key",
            "request_id",
            "correlation_id",
            "amount",
            "currency",
            "started_at",
            "processing_started_at",
            "completed_at",
            "failed_at",
            "cancelled_at",
            "expired_at",
            "duration_ms",
            "failure_code",
            "failure_message",
            "provider_response_code",
            "provider_response_message",
            "request_metadata",
            "response_metadata",
            "metadata",
        }

        if update_fields is not None:
            requested_fields = set(update_fields)
            if requested_fields != set(attributes):
                raise ValidationError(
                    "update_fields must contain exactly the supplied attribute names."
                )
        else:
            requested_fields = set(attributes)

        invalid_fields = requested_fields - allowed_fields
        if invalid_fields:
            raise ValidationError(
                {
                    "fields": (
                        "These fields cannot be updated through this service: "
                        + ", ".join(sorted(invalid_fields))
                    )
                }
            )

        for field_name, value in attributes.items():
            setattr(attempt, field_name, value)

        try:
            attempt.save()
        except IntegrityError as exc:
            raise ValidationError(
                "The updated attempt conflicts with an existing attempt."
            ) from exc

        return attempt

    @classmethod
    @db_transaction.atomic
    def start_processing(
        cls,
        attempt,
        *,
        status=None,
        processing_started_at=None,
        provider_reference=None,
        request_id=None,
        correlation_id=None,
        request_metadata=None,
    ):
        """Move a pending attempt into processing."""
        attempt = cls._resolve_attempt(attempt, lock=True)

        if attempt.outcome != cls.MODEL.Outcome.PENDING:
            raise ValidationError(
                {"outcome": "Only a pending attempt can start processing."}
            )

        attributes = {
            "outcome": cls.MODEL.Outcome.PROCESSING,
            "processing_started_at": (
                processing_started_at or timezone.now()
            ),
        }

        if status is not None:
            attributes["status"] = status
        if provider_reference is not None:
            attributes["provider_reference"] = provider_reference
        if request_id is not None:
            attributes["request_id"] = request_id
        if correlation_id is not None:
            attributes["correlation_id"] = correlation_id
        if request_metadata is not None:
            attributes["request_metadata"] = request_metadata

        for field_name, value in attributes.items():
            setattr(attempt, field_name, value)

        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def mark_successful(
        cls,
        attempt,
        *,
        status=None,
        completed_at=None,
        duration_ms=None,
        provider_reference=None,
        provider_response_code=None,
        provider_response_message=None,
        response_metadata=None,
        metadata=None,
    ):
        """Mark an attempt successful and record its completion details."""
        attempt = cls._resolve_attempt(attempt, lock=True)
        cls._ensure_non_terminal(attempt)

        attempt.outcome = cls.MODEL.Outcome.SUCCESS
        attempt.completed_at = completed_at or timezone.now()
        attempt.failed_at = None
        attempt.cancelled_at = None
        attempt.expired_at = None
        attempt.failure_code = ""
        attempt.failure_message = ""

        cls._assign_optional(
            attempt,
            {
                "status": status,
                "duration_ms": duration_ms,
                "provider_reference": provider_reference,
                "provider_response_code": provider_response_code,
                "provider_response_message": provider_response_message,
                "response_metadata": response_metadata,
                "metadata": metadata,
            },
        )

        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def mark_failed(
        cls,
        attempt,
        *,
        failure_code="",
        failure_message="",
        status=None,
        failed_at=None,
        duration_ms=None,
        provider_reference=None,
        provider_response_code=None,
        provider_response_message=None,
        response_metadata=None,
        metadata=None,
    ):
        """Mark an attempt failed with at least one failure detail."""
        attempt = cls._resolve_attempt(attempt, lock=True)
        cls._ensure_non_terminal(attempt)

        if not failure_code and not failure_message:
            raise ValidationError(
                {
                    "failure_message": (
                        "A failed attempt requires a failure code or message."
                    )
                }
            )

        attempt.outcome = cls.MODEL.Outcome.FAILURE
        attempt.failed_at = failed_at or timezone.now()
        attempt.completed_at = None
        attempt.cancelled_at = None
        attempt.expired_at = None
        attempt.failure_code = failure_code
        attempt.failure_message = failure_message

        cls._assign_optional(
            attempt,
            {
                "status": status,
                "duration_ms": duration_ms,
                "provider_reference": provider_reference,
                "provider_response_code": provider_response_code,
                "provider_response_message": provider_response_message,
                "response_metadata": response_metadata,
                "metadata": metadata,
            },
        )

        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def mark_cancelled(
        cls,
        attempt,
        *,
        status=None,
        cancelled_at=None,
        duration_ms=None,
        metadata=None,
    ):
        """Mark a non-terminal attempt as cancelled."""
        attempt = cls._resolve_attempt(attempt, lock=True)
        cls._ensure_non_terminal(attempt)

        attempt.outcome = cls.MODEL.Outcome.CANCELLED
        attempt.cancelled_at = cancelled_at or timezone.now()
        attempt.completed_at = None
        attempt.failed_at = None
        attempt.expired_at = None

        cls._assign_optional(
            attempt,
            {
                "status": status,
                "duration_ms": duration_ms,
                "metadata": metadata,
            },
        )

        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def mark_expired(
        cls,
        attempt,
        *,
        status=None,
        expired_at=None,
        duration_ms=None,
        metadata=None,
    ):
        """Mark a non-terminal attempt as expired."""
        attempt = cls._resolve_attempt(attempt, lock=True)
        cls._ensure_non_terminal(attempt)

        attempt.outcome = cls.MODEL.Outcome.EXPIRED
        attempt.expired_at = expired_at or timezone.now()
        attempt.completed_at = None
        attempt.failed_at = None
        attempt.cancelled_at = None

        cls._assign_optional(
            attempt,
            {
                "status": status,
                "duration_ms": duration_ms,
                "metadata": metadata,
            },
        )

        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def mark_unknown(
        cls,
        attempt,
        *,
        status=None,
        metadata=None,
    ):
        """
        Mark an attempt's outcome as unknown when the provider response
        cannot establish a definitive result.
        """
        attempt = cls._resolve_attempt(attempt, lock=True)
        cls._ensure_non_terminal(attempt)

        attempt.outcome = cls.MODEL.Outcome.UNKNOWN
        attempt.completed_at = None
        attempt.failed_at = None
        attempt.cancelled_at = None
        attempt.expired_at = None

        cls._assign_optional(
            attempt,
            {
                "status": status,
                "metadata": metadata,
            },
        )

        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def record_provider_response(
        cls,
        attempt,
        *,
        response_code="",
        response_message="",
        response_metadata=None,
        provider_reference=None,
        request_id=None,
        correlation_id=None,
    ):
        """Record provider response and tracing information."""
        attempt = cls._resolve_attempt(attempt, lock=True)

        attempt.provider_response_code = response_code
        attempt.provider_response_message = response_message

        cls._assign_optional(
            attempt,
            {
                "response_metadata": response_metadata,
                "provider_reference": provider_reference,
                "request_id": request_id,
                "correlation_id": correlation_id,
            },
        )

        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def record_duration(cls, attempt, duration_ms):
        """Record the measured duration of an attempt."""
        attempt = cls._resolve_attempt(attempt, lock=True)

        if duration_ms is None or duration_ms < 0:
            raise ValidationError(
                {"duration_ms": "Duration must be a non-negative integer."}
            )

        if isinstance(duration_ms, bool) or not isinstance(duration_ms, int):
            raise ValidationError(
                {"duration_ms": "Duration must be a non-negative integer."}
            )

        attempt.duration_ms = duration_ms
        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def assign_status(cls, attempt, status):
        """Assign a compatible active transaction status to an attempt."""
        attempt = cls._resolve_attempt(attempt, lock=True)

        if status is None:
            raise ValidationError({"status": "A status is required."})

        attempt.status = status
        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def clear_status(cls, attempt):
        """Remove the optional status association from an attempt."""
        attempt = cls._resolve_attempt(attempt, lock=True)
        attempt.status = None
        attempt.save()
        return attempt

    @classmethod
    @db_transaction.atomic
    def delete_attempt(cls, attempt):
        """Delete an attempt."""
        attempt = cls._resolve_attempt(attempt, lock=True)
        attempt.delete()
        return True

    @classmethod
    @db_transaction.atomic
    def delete_attempts_for_transaction(cls, transaction):
        """Delete all attempts belonging to a transaction."""
        if transaction is None:
            raise ValidationError(
                {"transaction": "A parent transaction is required."}
            )

        queryset = cls.MODEL.objects.select_for_update().filter(
            transaction=transaction
        )
        deleted_count, _ = queryset.delete()
        return deleted_count

    @classmethod
    def get_attempt(cls, attempt_id):
        """Retrieve an attempt by primary key."""
        return get_payment_provider_transaction_attempt_by_id(attempt_id)

    @classmethod
    def get_attempt_or_raise(cls, attempt_id):
        """Retrieve an attempt or raise a validation error."""
        attempt = cls.get_attempt(attempt_id)
        if attempt is None:
            raise ValidationError(
                {"attempt": "The requested transaction attempt does not exist."}
            )
        return attempt

    @classmethod
    def get_attempt_by_transaction_and_number(
        cls,
        transaction,
        attempt_number,
    ):
        return get_payment_provider_transaction_attempt_by_transaction_and_number(
            transaction,
            attempt_number,
        )

    @classmethod
    def get_attempt_by_idempotency_key(cls, transaction, idempotency_key):
        return get_payment_provider_transaction_attempt_by_idempotency_key(
            transaction,
            idempotency_key,
        )

    @classmethod
    def get_attempt_by_provider_reference(
        cls,
        transaction,
        provider_reference,
    ):
        return get_payment_provider_transaction_attempt_by_provider_reference(
            transaction,
            provider_reference,
        )

    @classmethod
    def get_attempt_by_request_id(cls, request_id):
        return get_payment_provider_transaction_attempt_by_request_id(
            request_id
        )

    @classmethod
    def get_attempts_by_correlation_id(cls, correlation_id):
        return get_payment_provider_transaction_attempts_by_correlation_id(
            correlation_id
        )

    @classmethod
    def get_attempts(cls, queryset=None, **filters):
        """Return attempts after applying the selector's supported filters."""
        return filter_payment_provider_transaction_attempts(
            queryset=queryset,
            **filters,
        )

    @classmethod
    def get_attempt_queryset(cls):
        return get_payment_provider_transaction_attempt_queryset()

    @classmethod
    def get_attempts_by_transaction(cls, transaction):
        return get_payment_provider_transaction_attempts_by_transaction(
            transaction
        )

    @classmethod
    def get_attempts_by_provider(cls, provider):
        return get_payment_provider_transaction_attempts_by_provider(
            provider
        )

    @classmethod
    def get_attempts_by_status(cls, status):
        return get_payment_provider_transaction_attempts_by_status(status)

    @classmethod
    def get_attempts_by_outcome(cls, outcome):
        return get_payment_provider_transaction_attempts_by_outcome(outcome)

    @classmethod
    def get_attempts_by_type(cls, attempt_type):
        return get_payment_provider_transaction_attempts_by_type(
            attempt_type
        )

    @classmethod
    def get_attempts_by_source(cls, source):
        return get_payment_provider_transaction_attempts_by_source(source)

    @classmethod
    def get_attempts_by_request_id(cls, request_id):
        return get_payment_provider_transaction_attempts_by_request_id(
            request_id
        )

    @classmethod
    def get_attempts_by_provider_reference(cls, provider_reference):
        return get_payment_provider_transaction_attempts_by_provider_reference(
            provider_reference
        )

    @classmethod
    def get_attempts_by_idempotency_key(cls, idempotency_key):
        from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_attempt_selector import (
            get_payment_provider_transaction_attempts_by_idempotency_key,
        )

        return get_payment_provider_transaction_attempts_by_idempotency_key(
            idempotency_key
        )

    @classmethod
    def get_attempts_by_period(cls, start, end=None, *, field="started_at"):
        return get_payment_provider_transaction_attempts_by_period(
            start,
            end,
            field=field,
        )

    @classmethod
    def get_recent_attempts(
        cls,
        *,
        limit=10,
        transaction=None,
        provider=None,
    ):
        return get_recent_payment_provider_transaction_attempts(
            limit=limit,
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_latest_attempt(cls, transaction):
        return get_latest_payment_provider_transaction_attempt(transaction)

    @classmethod
    def get_first_attempt(cls, transaction):
        return get_first_payment_provider_transaction_attempt(transaction)

    @classmethod
    def get_next_attempt_number(cls, transaction, *, lock=False):
        """
        Return the next attempt number.

        Call with lock=True from an atomic operation to serialize sequence
        allocation for a transaction.
        """
        if transaction is None:
            return 1

        if not lock:
            return get_next_payment_provider_transaction_attempt_number(
                transaction
            )

        latest_number = (
            cls.MODEL.objects.select_for_update()
            .filter(transaction=transaction)
            .order_by("-attempt_number")
            .values_list("attempt_number", flat=True)
            .first()
        )
        return (latest_number or 0) + 1

    @classmethod
    def get_attempt_count(
        cls,
        *,
        transaction=None,
        provider=None,
        outcome=None,
        attempt_type=None,
        source=None,
    ):
        return get_payment_provider_transaction_attempt_count(
            transaction=transaction,
            provider=provider,
            outcome=outcome,
            attempt_type=attempt_type,
            source=source,
        )

    @classmethod
    def get_attempts_grouped_by_outcome(
        cls,
        *,
        transaction=None,
        provider=None,
    ):
        return get_payment_provider_transaction_attempts_grouped_by_outcome(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_attempts_grouped_by_type(
        cls,
        *,
        transaction=None,
        provider=None,
    ):
        return get_payment_provider_transaction_attempts_grouped_by_type(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_successful_attempts(cls, *, transaction=None, provider=None):
        return get_successful_payment_provider_transaction_attempts(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_failed_attempts(cls, *, transaction=None, provider=None):
        return get_failed_payment_provider_transaction_attempts(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_pending_attempts(cls, *, transaction=None, provider=None):
        return get_pending_payment_provider_transaction_attempts(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_processing_attempts(cls, *, transaction=None, provider=None):
        return get_processing_payment_provider_transaction_attempts(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_terminal_attempts(cls, *, transaction=None, provider=None):
        return get_terminal_payment_provider_transaction_attempts(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_retry_attempts(cls, *, transaction=None, provider=None):
        return get_retry_payment_provider_transaction_attempts(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_failover_attempts(cls, *, transaction=None, provider=None):
        return get_failover_payment_provider_transaction_attempts(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_attempts_with_failure_details(
        cls,
        *,
        transaction=None,
        provider=None,
    ):
        return get_payment_provider_transaction_attempts_with_failure_details(
            transaction=transaction,
            provider=provider,
        )

    @classmethod
    def get_attempts_without_status(cls):
        return get_payment_provider_transaction_attempts_without_status()

    @classmethod
    def get_attempts_with_status(cls):
        return get_payment_provider_transaction_attempts_with_status()

    @classmethod
    def get_attempts_started_since(cls, timestamp=None):
        return get_payment_provider_transaction_attempts_started_since(
            timestamp
        )

    @classmethod
    def get_attempts_completed_since(cls, timestamp=None):
        return get_payment_provider_transaction_attempts_completed_since(
            timestamp
        )

    @classmethod
    def get_attempts_failed_since(cls, timestamp=None):
        return get_payment_provider_transaction_attempts_failed_since(
            timestamp
        )

    @classmethod
    def get_attempts_with_duration(cls):
        return get_payment_provider_transaction_attempts_with_duration()

    @classmethod
    def get_attempts_without_duration(cls):
        return get_payment_provider_transaction_attempts_without_duration()

    @classmethod
    def get_long_running_attempts(cls, minimum_duration_ms):
        return get_long_running_payment_provider_transaction_attempts(
            minimum_duration_ms
        )

    @classmethod
    def get_transaction_history(cls, transaction):
        return get_payment_provider_transaction_attempts_for_transaction_history(
            transaction
        )

    @classmethod
    def get_attempts_for_provider_reconciliation(
        cls,
        provider,
        *,
        start=None,
        end=None,
    ):
        return get_payment_provider_transaction_attempts_for_provider_reconciliation(
            provider,
            start=start,
            end=end,
        )

    @classmethod
    def get_attempts_for_metadata_value(cls, field_name, key, value):
        return get_payment_provider_transaction_attempts_for_metadata_value(
            field_name,
            key,
            value,
        )

    @classmethod
    def get_attempts_for_amount_range(cls, minimum=None, maximum=None):
        if minimum is not None and maximum is not None:
            if Decimal(str(minimum)) > Decimal(str(maximum)):
                raise ValidationError(
                    {"amount": "Minimum amount cannot exceed maximum amount."}
                )

        return get_payment_provider_transaction_attempts_for_amount_range(
            minimum,
            maximum,
        )

    @classmethod
    def get_ordered_attempts(
        cls,
        *,
        order_by="started_at",
        descending=False,
        queryset=None,
    ):
        return get_payment_provider_transaction_attempts_ordered(
            order_by=order_by,
            descending=descending,
            queryset=queryset,
        )

    @classmethod
    def get_attempts_with_related_data(cls):
        return get_payment_provider_transaction_attempts_with_related_data()

    @classmethod
    def get_dashboard_attempts(
        cls,
        *,
        provider=None,
        start=None,
        end=None,
        limit=100,
    ):
        return get_payment_provider_transaction_attempts_for_dashboard(
            provider=provider,
            start=start,
            end=end,
            limit=limit,
        )

    @classmethod
    def create_retry_attempt(
        cls,
        transaction,
        *,
        source=PaymentProviderTransactionAttempt.Source.PLATFORM,
        **attributes,
    ):
        """Create a retry attempt using the next transaction sequence."""
        return cls.create_attempt(
            transaction=transaction,
            attempt_type=PaymentProviderTransactionAttempt.AttemptType.RETRY,
            source=source,
            **attributes,
        )

    @classmethod
    def create_failover_attempt(
        cls,
        transaction,
        *,
        source=PaymentProviderTransactionAttempt.Source.PLATFORM,
        **attributes,
    ):
        """Create a failover attempt using the next transaction sequence."""
        return cls.create_attempt(
            transaction=transaction,
            attempt_type=PaymentProviderTransactionAttempt.AttemptType.FAILOVER,
            source=source,
            **attributes,
        )

    @classmethod
    def create_recovery_attempt(
        cls,
        transaction,
        *,
        source=PaymentProviderTransactionAttempt.Source.SYSTEM,
        **attributes,
    ):
        """Create a recovery attempt using the next transaction sequence."""
        return cls.create_attempt(
            transaction=transaction,
            attempt_type=PaymentProviderTransactionAttempt.AttemptType.RECOVERY,
            source=source,
            **attributes,
        )

    @classmethod
    def _resolve_attempt(cls, attempt, *, lock=False):
        """Resolve an attempt instance or primary key."""
        if isinstance(attempt, cls.MODEL):
            attempt_id = attempt.pk
        else:
            attempt_id = attempt

        if not attempt_id:
            raise ValidationError({"attempt": "A valid attempt is required."})

        queryset = cls.MODEL.objects.all()
        if lock:
            queryset = queryset.select_for_update()

        resolved = queryset.filter(pk=attempt_id).first()
        if resolved is None:
            raise ValidationError(
                {"attempt": "The requested transaction attempt does not exist."}
            )

        return resolved

    @classmethod
    def _ensure_non_terminal(cls, attempt):
        if attempt.outcome in cls.TERMINAL_OUTCOMES:
            raise ValidationError(
                {"outcome": "A terminal attempt cannot transition to another outcome."}
            )

    @staticmethod
    def _assign_optional(instance, attributes):
        for field_name, value in attributes.items():
            if value is not None:
                setattr(instance, field_name, value)