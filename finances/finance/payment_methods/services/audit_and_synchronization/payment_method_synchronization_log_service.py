from __future__ import annotations

from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization_log import (
    PaymentMethodSynchronizationLog,
)
from core.finance.payment_methods.selectors.audit_and_synchronization.payment_method_synchronization_log_selector import (
    get_critical_payment_method_synchronization_logs,
    get_error_payment_method_synchronization_logs,
    get_failed_payment_method_synchronization_logs,
    get_latest_payment_method_synchronization_failure,
    get_latest_payment_method_synchronization_log,
    get_latest_payment_method_synchronization_log_for_attempt,
    get_latest_payment_method_synchronization_success,
    get_payment_method_synchronization_log_by_id,
    get_payment_method_synchronization_log_by_provider_event_reference,
    get_payment_method_synchronization_log_queryset,
    get_payment_method_synchronization_logs,
    get_payment_method_synchronization_logs_by_actor,
    get_payment_method_synchronization_logs_by_correlation_id,
    get_payment_method_synchronization_logs_by_event_key,
    get_payment_method_synchronization_logs_by_event_type,
    get_payment_method_synchronization_logs_by_idempotency_key,
    get_payment_method_synchronization_logs_by_outcome,
    get_payment_method_synchronization_logs_by_severity,
    get_payment_method_synchronization_logs_for_attempt,
    get_payment_method_synchronization_logs_for_payment_method,
    get_payment_method_synchronization_logs_for_provider,
    get_payment_method_synchronization_logs_for_synchronization,
    get_payment_method_synchronization_logs_with_request_summaries,
    get_payment_method_synchronization_logs_with_response_summaries,
    get_successful_payment_method_synchronization_logs,
    get_terminal_payment_method_synchronization_logs,
    get_unsuccessful_payment_method_synchronization_logs,
)


class PaymentMethodSynchronizationLogService:
    """
    Coordinate the creation and retrieval of immutable synchronization logs.

    Synchronization logs preserve historical events. They are append-only:
    this service deliberately exposes no update or delete operations.

    Request summaries, response summaries, event metadata, messages, and
    error descriptions must contain sanitized, non-sensitive information.
    The model validates metadata keys and the remaining model constraints
    before persistence.
    """

    MODEL = PaymentMethodSynchronizationLog

    @classmethod
    @transaction.atomic
    def create_log(
        cls,
        *,
        synchronization_id: UUID | str,
        event_type: str,
        outcome: str | None = None,
        severity: str | None = None,
        status: str | None = None,
        previous_status: str | None = None,
        direction: str | None = None,
        trigger: str | None = None,
        attempt_number: int = 0,
        event_key: str = "",
        correlation_id: str = "",
        idempotency_key: str = "",
        provider_event_reference: str = "",
        actor_type: str | None = None,
        actor_reference: str = "",
        source: str = "",
        operation: str = "",
        message: str = "",
        error_code: str = "",
        error_message: str = "",
        request_summary: dict[str, Any] | None = None,
        response_summary: dict[str, Any] | None = None,
        event_metadata: dict[str, Any] | None = None,
        started_at=None,
        completed_at=None,
        occurred_at=None,
        duration_ms: int | None = None,
    ) -> PaymentMethodSynchronizationLog:
        """
        Create one immutable synchronization log entry.

        The synchronization relationship is supplied by its primary key.
        Event validation and sensitive-metadata checks are delegated to the
        model's full_clean implementation.
        """
        synchronization_id = cls._normalize_uuid(
            synchronization_id,
            field="synchronization_id",
        )

        values = {
            "synchronization_id": synchronization_id,
            "event_type": event_type,
            "attempt_number": attempt_number,
            "event_key": event_key,
            "correlation_id": correlation_id,
            "idempotency_key": idempotency_key,
            "provider_event_reference": provider_event_reference,
            "actor_reference": actor_reference,
            "source": source,
            "operation": operation,
            "message": message,
            "error_code": error_code,
            "error_message": error_message,
            "request_summary": (
                {} if request_summary is None else request_summary
            ),
            "response_summary": (
                {} if response_summary is None else response_summary
            ),
            "event_metadata": (
                {} if event_metadata is None else event_metadata
            ),
            "started_at": started_at,
            "completed_at": completed_at,
            "duration_ms": duration_ms,
        }

        optional_values = {
            "outcome": outcome,
            "severity": severity,
            "status": status,
            "previous_status": previous_status,
            "direction": direction,
            "trigger": trigger,
            "actor_type": actor_type,
            "occurred_at": occurred_at,
        }

        values.update(
            {
                field: value
                for field, value in optional_values.items()
                if value is not None
            }
        )

        log = cls.MODEL(**values)

        try:
            log.full_clean()
            log.save(force_insert=True)
        except IntegrityError as exc:
            raise ValidationError(
                "The synchronization log could not be created because "
                "one or more related records or database constraints "
                "were not satisfied."
            ) from exc

        return log

    @classmethod
    @transaction.atomic
    def record_event(
        cls,
        *,
        synchronization_id: UUID | str,
        event_type: str,
        **event_data: Any,
    ) -> PaymentMethodSynchronizationLog:
        """
        Record a synchronization lifecycle event.

        This is the event-oriented entry point for callers that already have
        an event payload. It uses the same validation and persistence path
        as create_log.
        """
        return cls.create_log(
            synchronization_id=synchronization_id,
            event_type=event_type,
            **event_data,
        )

    @classmethod
    @transaction.atomic
    def create_logs(
        cls,
        *,
        synchronization_id: UUID | str,
        events: Iterable[dict[str, Any]],
    ) -> list[PaymentMethodSynchronizationLog]:
        """
        Create multiple immutable events for one synchronization atomically.

        Each event must provide event_type. If any event is invalid, the
        transaction is rolled back and no entries from this batch persist.
        """
        synchronization_id = cls._normalize_uuid(
            synchronization_id,
            field="synchronization_id",
        )

        if isinstance(events, (str, bytes, dict)):
            raise ValidationError(
                {"events": "Events must be an iterable of event dictionaries."}
            )

        created_logs = []

        for index, event_data in enumerate(events):
            if not isinstance(event_data, dict):
                raise ValidationError(
                    {
                        "events": (
                            f"Event at position {index} must be a dictionary."
                        )
                    }
                )

            event_values = dict(event_data)
            event_type = event_values.pop("event_type", None)

            if not event_type:
                raise ValidationError(
                    {
                        "events": (
                            f"Event at position {index} must include event_type."
                        )
                    }
                )

            if "synchronization_id" in event_values:
                supplied_id = cls._normalize_uuid(
                    event_values.pop("synchronization_id"),
                    field="synchronization_id",
                )
                if supplied_id != synchronization_id:
                    raise ValidationError(
                        {
                            "events": (
                                "All events in a batch must belong to the "
                                "specified synchronization."
                            )
                        }
                    )

            created_logs.append(
                cls.create_log(
                    synchronization_id=synchronization_id,
                    event_type=event_type,
                    **event_values,
                )
            )

        return created_logs

    @classmethod
    def get_log(
        cls,
        log_id: UUID | str,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
    ) -> PaymentMethodSynchronizationLog | None:
        """Retrieve a log by ID, optionally scoped to related records."""
        log_id = cls._normalize_uuid(log_id, field="log_id")

        filters = {
            "synchronization_id": synchronization_id,
            "payment_method_id": payment_method_id,
            "provider_id": provider_id,
        }
        normalized_filters = {
            field: cls._normalize_uuid(value, field=field)
            for field, value in filters.items()
            if value is not None
        }

        return get_payment_method_synchronization_log_by_id(
            log_id,
            **normalized_filters,
            select_related=select_related,
        )

    @classmethod
    def get_logs(
        cls,
        *,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return synchronization logs matching the supplied filters."""
        return get_payment_method_synchronization_logs(
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_queryset(
        cls,
        *,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return the filterable synchronization-log queryset."""
        return get_payment_method_synchronization_log_queryset(
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_for_synchronization(
        cls,
        synchronization_id: UUID | str,
        *,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return historical events for one synchronization."""
        synchronization_id = cls._normalize_uuid(
            synchronization_id,
            field="synchronization_id",
        )

        return get_payment_method_synchronization_logs_for_synchronization(
            synchronization_id,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_for_payment_method(
        cls,
        payment_method_id: UUID | str,
        *,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return synchronization history associated with a payment method."""
        payment_method_id = cls._normalize_uuid(
            payment_method_id,
            field="payment_method_id",
        )

        return get_payment_method_synchronization_logs_for_payment_method(
            payment_method_id,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_for_provider(
        cls,
        provider_id: UUID | str,
        *,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return synchronization history associated with a provider."""
        provider_id = cls._normalize_uuid(
            provider_id,
            field="provider_id",
        )

        return get_payment_method_synchronization_logs_for_provider(
            provider_id,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_for_attempt(
        cls,
        synchronization_id: UUID | str,
        attempt_number: int,
        *,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return events associated with one synchronization attempt."""
        synchronization_id = cls._normalize_uuid(
            synchronization_id,
            field="synchronization_id",
        )

        return get_payment_method_synchronization_logs_for_attempt(
            synchronization_id,
            attempt_number,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_latest(
        cls,
        synchronization_id: UUID | str,
        *,
        select_related: bool = True,
        **filters: Any,
    ) -> PaymentMethodSynchronizationLog | None:
        """Return the latest event for a synchronization."""
        synchronization_id = cls._normalize_uuid(
            synchronization_id,
            field="synchronization_id",
        )

        return get_latest_payment_method_synchronization_log(
            synchronization_id,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_latest_for_attempt(
        cls,
        synchronization_id: UUID | str,
        attempt_number: int,
        *,
        select_related: bool = True,
    ) -> PaymentMethodSynchronizationLog | None:
        """Return the latest event for a specific attempt."""
        synchronization_id = cls._normalize_uuid(
            synchronization_id,
            field="synchronization_id",
        )

        return get_latest_payment_method_synchronization_log_for_attempt(
            synchronization_id,
            attempt_number,
            select_related=select_related,
        )

    @classmethod
    def get_latest_failure(
        cls,
        synchronization_id: UUID | str,
        *,
        select_related: bool = True,
    ) -> PaymentMethodSynchronizationLog | None:
        """Return the latest failure event for a synchronization."""
        synchronization_id = cls._normalize_uuid(
            synchronization_id,
            field="synchronization_id",
        )

        return get_latest_payment_method_synchronization_failure(
            synchronization_id,
            select_related=select_related,
        )

    @classmethod
    def get_latest_success(
        cls,
        synchronization_id: UUID | str,
        *,
        select_related: bool = True,
    ) -> PaymentMethodSynchronizationLog | None:
        """Return the latest successful event for a synchronization."""
        synchronization_id = cls._normalize_uuid(
            synchronization_id,
            field="synchronization_id",
        )

        return get_latest_payment_method_synchronization_success(
            synchronization_id,
            select_related=select_related,
        )

    @classmethod
    def get_by_provider_event_reference(
        cls,
        provider_event_reference: str,
        *,
        synchronization_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
    ) -> PaymentMethodSynchronizationLog | None:
        """Retrieve an event using its provider-assigned event reference."""
        filters = {}

        if synchronization_id is not None:
            filters["synchronization_id"] = cls._normalize_uuid(
                synchronization_id,
                field="synchronization_id",
            )

        if provider_id is not None:
            filters["provider_id"] = cls._normalize_uuid(
                provider_id,
                field="provider_id",
            )

        return get_payment_method_synchronization_log_by_provider_event_reference(
            provider_event_reference,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_by_correlation_id(
        cls,
        correlation_id: str,
        *,
        synchronization_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Retrieve events sharing a correlation identifier."""
        if synchronization_id is not None:
            synchronization_id = cls._normalize_uuid(
                synchronization_id,
                field="synchronization_id",
            )

        if provider_id is not None:
            provider_id = cls._normalize_uuid(
                provider_id,
                field="provider_id",
            )

        return get_payment_method_synchronization_logs_by_correlation_id(
            correlation_id,
            synchronization_id=synchronization_id,
            provider_id=provider_id,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_by_idempotency_key(
        cls,
        idempotency_key: str,
        *,
        synchronization_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
    ) -> QuerySet:
        """Retrieve events associated with an idempotency key."""
        if synchronization_id is not None:
            synchronization_id = cls._normalize_uuid(
                synchronization_id,
                field="synchronization_id",
            )

        if provider_id is not None:
            provider_id = cls._normalize_uuid(
                provider_id,
                field="provider_id",
            )

        return get_payment_method_synchronization_logs_by_idempotency_key(
            idempotency_key,
            synchronization_id=synchronization_id,
            provider_id=provider_id,
            select_related=select_related,
        )

    @classmethod
    def get_by_event_key(
        cls,
        event_key: str,
        *,
        synchronization_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
    ) -> QuerySet:
        """Retrieve events matching a stable event key."""
        if synchronization_id is not None:
            synchronization_id = cls._normalize_uuid(
                synchronization_id,
                field="synchronization_id",
            )

        if provider_id is not None:
            provider_id = cls._normalize_uuid(
                provider_id,
                field="provider_id",
            )

        return get_payment_method_synchronization_logs_by_event_key(
            event_key,
            synchronization_id=synchronization_id,
            provider_id=provider_id,
            select_related=select_related,
        )

    @classmethod
    def get_by_actor(
        cls,
        actor_type: str,
        *,
        actor_reference: str | None = None,
        synchronization_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Retrieve events generated by a particular actor."""
        if synchronization_id is not None:
            synchronization_id = cls._normalize_uuid(
                synchronization_id,
                field="synchronization_id",
            )

        if provider_id is not None:
            provider_id = cls._normalize_uuid(
                provider_id,
                field="provider_id",
            )

        return get_payment_method_synchronization_logs_by_actor(
            actor_type,
            actor_reference=actor_reference,
            synchronization_id=synchronization_id,
            provider_id=provider_id,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_by_event_type(
        cls,
        event_type: str,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Retrieve events of a particular lifecycle event type."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_payment_method_synchronization_logs_by_event_type(
            event_type,
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_by_outcome(
        cls,
        outcome: str,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Retrieve events with a particular recorded outcome."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_payment_method_synchronization_logs_by_outcome(
            outcome,
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_by_severity(
        cls,
        severity: str,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Retrieve events with a particular severity level."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_payment_method_synchronization_logs_by_severity(
            severity,
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_successful(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return events with a successful outcome."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_successful_payment_method_synchronization_logs(
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_failed(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return events with a failure outcome."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_failed_payment_method_synchronization_logs(
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_unsuccessful(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return events with failure or partial outcomes."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_unsuccessful_payment_method_synchronization_logs(
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_errors(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        minimum_severity: str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return events containing error information."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_error_payment_method_synchronization_logs(
            **normalized,
            minimum_severity=minimum_severity,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_critical(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return error- and critical-severity events."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_critical_payment_method_synchronization_logs(
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_terminal(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        event_type: str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return events that represent terminal synchronization results."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_terminal_payment_method_synchronization_logs(
            **normalized,
            event_type=event_type,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_with_request_summaries(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return events containing request summaries."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_payment_method_synchronization_logs_with_request_summaries(
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def get_with_response_summaries(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
        select_related: bool = True,
        **filters: Any,
    ) -> QuerySet:
        """Return events containing response summaries."""
        normalized = cls._normalize_optional_relationship_ids(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
        )

        return get_payment_method_synchronization_logs_with_response_summaries(
            **normalized,
            select_related=select_related,
            **filters,
        )

    @classmethod
    def _normalize_optional_relationship_ids(
        cls,
        *,
        synchronization_id: UUID | str | None = None,
        payment_method_id: UUID | str | None = None,
        provider_id: UUID | str | None = None,
    ) -> dict[str, UUID]:
        """Normalize optional relationship identifiers for selector calls."""
        values = {
            "synchronization_id": synchronization_id,
            "payment_method_id": payment_method_id,
            "provider_id": provider_id,
        }

        return {
            field: cls._normalize_uuid(value, field=field)
            for field, value in values.items()
            if value is not None
        }

    @staticmethod
    def _normalize_uuid(value: UUID | str, *, field: str) -> UUID:
        """Normalize a UUID value and raise a field-specific validation error."""
        if isinstance(value, UUID):
            return value

        try:
            return UUID(str(value))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValidationError(
                {field: "A valid UUID is required."}
            ) from exc