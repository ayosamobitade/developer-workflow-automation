from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_integration_log import (
    PaymentProviderIntegrationLog,
)
from core.finance.payment_providers.selectors.provider_audit.payment_provider_integration_log_selector import (
    PaymentProviderIntegrationLogSelector,
)


class PaymentProviderIntegrationLogService:
    """Business operations for payment provider integration logs."""

    model = PaymentProviderIntegrationLog
    selector = PaymentProviderIntegrationLogSelector

    MUTABLE_FIELDS = {
        "event_type",
        "status",
        "environment",
        "severity",
        "trigger_type",
        "reference",
        "correlation_id",
        "operation",
        "name",
        "description",
        "message",
        "request_data",
        "response_data",
        "context",
        "error_code",
        "error_message",
        "initiated_by",
        "source",
        "duration_ms",
        "retry_count",
        "started_at",
        "completed_at",
        "is_active",
        "is_sensitive",
        "metadata",
    }

    @classmethod
    @transaction.atomic
    def create_log(cls, *, provider, event_type, **data):
        """Create and persist an integration log."""
        if provider is None:
            raise ValidationError({"provider": "A payment provider is required."})

        log = cls.model(
            provider=provider,
            event_type=event_type,
            **cls._validated_fields(data),
        )
        log.full_clean()
        log.save()
        return log

    @classmethod
    @transaction.atomic
    def update_log(cls, log, **updates):
        """Update an existing log using explicitly supported fields."""
        log = cls._resolve_log(log)
        updates = cls._validated_fields(updates)

        for field_name, value in updates.items():
            setattr(log, field_name, value)

        log.full_clean()
        log.save()
        return log

    @classmethod
    @transaction.atomic
    def update_log_by_id(cls, log_id, **updates):
        """Retrieve and update a log by its primary key."""
        log = cls.get_log(log_id)
        if log is None:
            return None

        return cls.update_log(log, **updates)

    @classmethod
    @transaction.atomic
    def delete_log(cls, log):
        """Delete an integration log."""
        log = cls._resolve_log(log)
        log.delete()
        return True

    @classmethod
    @transaction.atomic
    def delete_log_by_id(cls, log_id):
        """Delete an integration log by its primary key."""
        log = cls.get_log(log_id)
        if log is None:
            return False

        log.delete()
        return True

    @classmethod
    def get_log(cls, log_id):
        """Retrieve a log by its primary key."""
        return cls.selector.get_by_id(log_id)

    @classmethod
    def get_log_by_reference(cls, reference):
        """Retrieve a log using its reference."""
        return cls.selector.get_by_reference(reference)

    @classmethod
    def get_provider_log_by_reference(cls, provider, reference):
        """Retrieve a provider-specific log using its reference."""
        return cls.selector.get_by_provider_and_reference(provider, reference)

    @classmethod
    def get_logs(cls):
        """Return all integration logs."""
        return cls.selector.get_all()

    @classmethod
    def get_provider_logs(cls, provider):
        """Return integration logs belonging to a provider."""
        return cls.selector.get_for_provider(provider)

    @classmethod
    def get_latest_provider_log(cls, provider):
        """Retrieve the latest integration log for a provider."""
        return cls.selector.get_latest_for_provider(provider)

    @classmethod
    def filter_logs(cls, **filters):
        """Return logs matching the supplied filter criteria."""
        return cls.selector.filter_records(**filters)

    @classmethod
    def search_logs(cls, query):
        """Search integration logs across supported searchable fields."""
        return cls.selector.search(query)

    @classmethod
    @transaction.atomic
    def start_integration(
        cls,
        *,
        provider,
        event_type,
        operation="",
        name="",
        description="",
        environment=PaymentProviderIntegrationLog.Environment.UNKNOWN,
        severity=PaymentProviderIntegrationLog.Severity.INFO,
        trigger_type=PaymentProviderIntegrationLog.TriggerType.MANUAL,
        reference="",
        correlation_id="",
        initiated_by="",
        source="",
        request_data=None,
        context=None,
        metadata=None,
        is_sensitive=False,
    ):
        """Create an integration log in the in-progress state."""
        now = timezone.now()

        return cls.create_log(
            provider=provider,
            event_type=event_type,
            status=PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            environment=environment,
            severity=severity,
            trigger_type=trigger_type,
            operation=operation,
            name=name,
            description=description,
            reference=reference,
            correlation_id=correlation_id,
            initiated_by=initiated_by,
            source=source,
            request_data=request_data or {},
            context=context or {},
            metadata=metadata or {},
            is_sensitive=is_sensitive,
            started_at=now,
        )

    @classmethod
    @transaction.atomic
    def complete_integration(
        cls,
        log,
        *,
        response_data=None,
        message="",
        context=None,
        metadata=None,
        duration_ms=None,
    ):
        """Mark an integration as successfully completed."""
        log = cls._resolve_log(log)
        cls._ensure_in_progress_or_pending(log)

        completed_at = timezone.now()
        updates = {
            "status": PaymentProviderIntegrationLog.Status.SUCCESS,
            "completed_at": completed_at,
            "error_code": "",
            "error_message": "",
        }

        if response_data is not None:
            updates["response_data"] = response_data

        if message:
            updates["message"] = message

        if context is not None:
            updates["context"] = cls._merge_dict(log.context, context)

        if metadata is not None:
            updates["metadata"] = cls._merge_dict(log.metadata, metadata)

        calculated_duration = cls._calculate_duration(
            log.started_at,
            completed_at,
        )
        updates["duration_ms"] = (
            duration_ms
            if duration_ms is not None
            else calculated_duration
        )

        return cls.update_log(log, **updates)

    @classmethod
    @transaction.atomic
    def fail_integration(
        cls,
        log,
        *,
        error_code="",
        error_message="",
        message="",
        response_data=None,
        context=None,
        metadata=None,
        duration_ms=None,
        severity=PaymentProviderIntegrationLog.Severity.ERROR,
    ):
        """Mark an integration as failed and record its error details."""
        log = cls._resolve_log(log)
        cls._ensure_in_progress_or_pending(log)

        completed_at = timezone.now()
        updates = {
            "status": PaymentProviderIntegrationLog.Status.FAILED,
            "completed_at": completed_at,
            "error_code": error_code,
            "error_message": error_message,
            "severity": severity,
        }

        if message:
            updates["message"] = message

        if response_data is not None:
            updates["response_data"] = response_data

        if context is not None:
            updates["context"] = cls._merge_dict(log.context, context)

        if metadata is not None:
            updates["metadata"] = cls._merge_dict(log.metadata, metadata)

        updates["duration_ms"] = (
            duration_ms
            if duration_ms is not None
            else cls._calculate_duration(log.started_at, completed_at)
        )

        return cls.update_log(log, **updates)

    @classmethod
    @transaction.atomic
    def mark_partial(
        cls,
        log,
        *,
        message="",
        error_code="",
        error_message="",
        response_data=None,
        duration_ms=None,
    ):
        """Mark an integration as partially successful."""
        log = cls._resolve_log(log)
        cls._ensure_in_progress_or_pending(log)

        completed_at = timezone.now()
        updates = {
            "status": PaymentProviderIntegrationLog.Status.PARTIAL,
            "completed_at": completed_at,
            "severity": PaymentProviderIntegrationLog.Severity.WARNING,
            "error_code": error_code,
            "error_message": error_message,
            "duration_ms": (
                duration_ms
                if duration_ms is not None
                else cls._calculate_duration(log.started_at, completed_at)
            ),
        }

        if message:
            updates["message"] = message

        if response_data is not None:
            updates["response_data"] = response_data

        return cls.update_log(log, **updates)

    @classmethod
    @transaction.atomic
    def cancel_integration(cls, log, *, message=""):
        """Cancel an integration that has not yet completed."""
        log = cls._resolve_log(log)
        cls._ensure_in_progress_or_pending(log)

        completed_at = timezone.now()
        updates = {
            "status": PaymentProviderIntegrationLog.Status.CANCELLED,
            "completed_at": completed_at,
            "duration_ms": cls._calculate_duration(
                log.started_at,
                completed_at,
            ),
        }

        if message:
            updates["message"] = message

        return cls.update_log(log, **updates)

    @classmethod
    @transaction.atomic
    def skip_integration(cls, log, *, message=""):
        """Mark an integration activity as skipped."""
        log = cls._resolve_log(log)
        cls._ensure_in_progress_or_pending(log)

        completed_at = timezone.now()
        updates = {
            "status": PaymentProviderIntegrationLog.Status.SKIPPED,
            "completed_at": completed_at,
            "duration_ms": cls._calculate_duration(
                log.started_at,
                completed_at,
            ),
        }

        if message:
            updates["message"] = message

        return cls.update_log(log, **updates)

    @classmethod
    @transaction.atomic
    def retry_integration(
        cls,
        log,
        *,
        initiated_by=None,
        trigger_type=PaymentProviderIntegrationLog.TriggerType.MANUAL,
        message="",
        request_data=None,
    ):
        """Reset a failed or completed activity for another attempt."""
        log = cls._resolve_log(log)

        retryable_statuses = {
            PaymentProviderIntegrationLog.Status.FAILED,
            PaymentProviderIntegrationLog.Status.PARTIAL,
            PaymentProviderIntegrationLog.Status.CANCELLED,
            PaymentProviderIntegrationLog.Status.SKIPPED,
        }

        if log.status not in retryable_statuses:
            raise ValidationError(
                {
                    "status": (
                        "Only failed, partially successful, cancelled, "
                        "or skipped integrations can be retried."
                    )
                }
            )

        now = timezone.now()
        updates = {
            "status": PaymentProviderIntegrationLog.Status.IN_PROGRESS,
            "trigger_type": trigger_type,
            "retry_count": log.retry_count + 1,
            "started_at": now,
            "completed_at": None,
            "duration_ms": None,
            "error_code": "",
            "error_message": "",
        }

        if initiated_by is not None:
            updates["initiated_by"] = initiated_by

        if message:
            updates["message"] = message

        if request_data is not None:
            updates["request_data"] = request_data

        return cls.update_log(log, **updates)

    @classmethod
    @transaction.atomic
    def record_event(
        cls,
        *,
        provider,
        event_type,
        status=PaymentProviderIntegrationLog.Status.SUCCESS,
        environment=PaymentProviderIntegrationLog.Environment.UNKNOWN,
        severity=PaymentProviderIntegrationLog.Severity.INFO,
        trigger_type=PaymentProviderIntegrationLog.TriggerType.SYSTEM,
        **data,
    ):
        """Record a completed or pending integration event."""
        if status in {
            PaymentProviderIntegrationLog.Status.SUCCESS,
            PaymentProviderIntegrationLog.Status.FAILED,
            PaymentProviderIntegrationLog.Status.PARTIAL,
        }:
            data.setdefault("completed_at", timezone.now())

        if status == PaymentProviderIntegrationLog.Status.IN_PROGRESS:
            data.setdefault("started_at", timezone.now())

        return cls.create_log(
            provider=provider,
            event_type=event_type,
            status=status,
            environment=environment,
            severity=severity,
            trigger_type=trigger_type,
            **data,
        )

    @classmethod
    @transaction.atomic
    def deactivate_log(cls, log):
        """Deactivate a log without deleting its audit history."""
        return cls.update_log(log, is_active=False)

    @classmethod
    @transaction.atomic
    def activate_log(cls, log):
        """Reactivate an inactive log."""
        return cls.update_log(log, is_active=True)

    @classmethod
    @transaction.atomic
    def mark_sensitive(cls, log):
        """Mark a log as containing sensitive information."""
        return cls.update_log(log, is_sensitive=True)

    @classmethod
    @transaction.atomic
    def mark_non_sensitive(cls, log):
        """Remove the sensitive classification from a log."""
        return cls.update_log(log, is_sensitive=False)

    @classmethod
    def get_logs_requiring_attention(cls, provider=None):
        """Return logs requiring operational attention."""
        queryset = cls.selector.get_requires_attention()

        if provider is not None:
            queryset = queryset.filter(
                provider_id=getattr(provider, "pk", provider)
            )

        return queryset

    @classmethod
    def get_provider_errors(cls, provider):
        """Return failed or error-bearing logs for a provider."""
        return cls.selector.get_errors_for_provider(provider)

    @classmethod
    def get_long_running_integrations(
        cls,
        *,
        at=None,
        threshold_seconds=300,
        provider=None,
    ):
        """Return unfinished integrations exceeding a duration threshold."""
        queryset = cls.selector.get_long_running(
            at=at,
            threshold_seconds=threshold_seconds,
        )

        if provider is not None:
            queryset = queryset.filter(
                provider_id=getattr(provider, "pk", provider)
            )

        return queryset

    @classmethod
    def get_recent_logs(cls, since=None, provider=None):
        """Return recently created integration logs."""
        queryset = cls.selector.get_recent(since=since)

        if provider is not None:
            queryset = queryset.filter(
                provider_id=getattr(provider, "pk", provider)
            )

        return queryset

    @classmethod
    def get_provider_summary(cls, provider):
        """Return aggregate integration statistics for a provider."""
        return cls.selector.get_provider_summary(provider)

    @classmethod
    def get_global_summary(cls):
        """Return aggregate integration statistics across all providers."""
        return cls.selector.get_global_summary()

    @classmethod
    def get_status_counts(cls, provider=None):
        """Return integration log counts grouped by status."""
        return cls.selector.get_count_by_status(provider=provider)

    @classmethod
    def get_event_type_counts(cls, provider=None):
        """Return integration log counts grouped by event type."""
        return cls.selector.get_count_by_event_type(provider=provider)

    @classmethod
    def get_environment_counts(cls, provider=None):
        """Return integration log counts grouped by environment."""
        return cls.selector.get_count_by_environment(provider=provider)

    @classmethod
    def get_severity_counts(cls, provider=None):
        """Return integration log counts grouped by severity."""
        return cls.selector.get_count_by_severity(provider=provider)

    @classmethod
    def _resolve_log(cls, log):
        """Resolve a log instance or primary key to a persisted instance."""
        if isinstance(log, cls.model):
            if log.pk is None:
                raise ValidationError("The integration log must be saved.")
            return log

        instance = cls.selector.get_by_id(log)
        if instance is None:
            raise ValidationError(
                {"log": "The requested integration log does not exist."}
            )

        return instance

    @classmethod
    def _validated_fields(cls, data):
        """Reject unsupported fields before applying model changes."""
        unsupported_fields = set(data) - cls.MUTABLE_FIELDS

        if unsupported_fields:
            raise ValidationError(
                {
                    field_name: "This field cannot be set through this service."
                    for field_name in sorted(unsupported_fields)
                }
            )

        return data

    @classmethod
    def _ensure_in_progress_or_pending(cls, log):
        """Ensure that a log can transition to a terminal state."""
        allowed_statuses = {
            PaymentProviderIntegrationLog.Status.PENDING,
            PaymentProviderIntegrationLog.Status.IN_PROGRESS,
        }

        if log.status not in allowed_statuses:
            raise ValidationError(
                {
                    "status": (
                        "This integration log has already reached a terminal "
                        "or non-retryable state."
                    )
                }
            )

    @staticmethod
    def _calculate_duration(started_at, completed_at):
        """Calculate elapsed time in milliseconds."""
        if started_at is None or completed_at is None:
            return None

        elapsed = (completed_at - started_at).total_seconds()
        return max(0, int(elapsed * 1000))

    @staticmethod
    def _merge_dict(existing, updates):
        """Merge dictionary updates without mutating the original value."""
        if not isinstance(existing, dict):
            existing = {}

        if not isinstance(updates, dict):
            raise ValidationError("The supplied value must be a dictionary.")

        return {**existing, **updates}